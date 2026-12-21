"""从这里组织一次实验。默认读取 config.py 的 Config()，也可用命令行参数覆盖，
便于不同成员把各自的实验写进命令、落到独立 --output 目录，避免改公共默认值。
"""
import argparse
import csv
import json
import os
import random
from dataclasses import asdict, replace

import numpy as np
import torch

from config import Config
from data import build_dataloaders
from models import build_model
from test import evaluate_test
from train import build_criterion, build_optimizer_and_scheduler, fit
from visualize import plot_confusion_matrix, plot_history, plot_prediction_examples


def parse_args(argv=None):
    """命令行参数覆盖 Config 字段；未给出的字段沿用 config.py 的默认值。"""
    parser = argparse.ArgumentParser(description="Beans 叶片病害识别 CNN 实验")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--output", default=None, help="结果输出目录，默认 outputs")
    parser.add_argument("--model", choices=["simple", "improved", "optimized"], default=None)
    parser.add_argument("--aug", action="store_true", default=None, help="启用参考数据增强")
    parser.add_argument("--aug-strategy", choices=["light", "leaf", "strong"], default=None)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--lr", type=float, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--optimizer", choices=["Adam", "AdamW", "SGD", "RMSprop"], default=None)
    parser.add_argument("--scheduler", choices=["step", "cosine", "plateau"], default=None)
    parser.add_argument("--early-stop", type=int, default=None, help="早停耐心轮数")
    parser.add_argument("--weight-decay", type=float, default=None)
    parser.add_argument("--class-weights", action="store_true", default=None)
    parser.add_argument("--sampler", choices=["weighted", "oversample"], default=None)
    parser.add_argument("--no-batchnorm", action="store_true", help="ImprovedCNN 关闭 BatchNorm")
    parser.add_argument("--dropout", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--device", default=None)

    args = parser.parse_args(argv)
    overrides = {}
    for key in (
        "data_dir", "output", "model", "aug_strategy", "epochs", "lr",
        "batch_size", "optimizer", "scheduler", "weight_decay", "dropout",
        "seed", "device",
    ):
        value = getattr(args, key)
        if value is not None:
            overrides[key] = value
    if args.aug is not None:
        overrides["augmentation"] = True
    if args.early_stop is not None:
        overrides["early_stopping_patience"] = args.early_stop
    if args.class_weights is not None:
        overrides["use_class_weights"] = True
    if args.sampler is not None:
        overrides["sampler_strategy"] = args.sampler
    if args.no_batchnorm:
        overrides["use_batchnorm"] = False

    # 命令行字段名与 Config 字段名不同的几项做一次映射
    rename = {
        "output": "output_dir",
        "model": "model_name",
        "aug_strategy": "augmentation_strategy",
        "lr": "learning_rate",
        "optimizer": "optimizer_name",
        "scheduler": "scheduler_name",
    }
    mapped = {rename.get(k, k): v for k, v in overrides.items()}
    return replace(Config(), **mapped)


def setup_device_and_seed(config):
    """选择可用设备并返回 torch.device。若指定 seed，设置随机种子。"""
    if config.device:
        device = torch.device(config.device)
    else:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if config.seed is not None:
        random.seed(config.seed)
        np.random.seed(config.seed)
        torch.manual_seed(config.seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(config.seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False

    print(f"使用设备: {device}，随机种子: {config.seed}")
    return device


def _write_history_csv(history, path):
    fieldnames = ["epoch", "train_loss", "val_loss", "train_accuracy", "val_accuracy", "lr"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in history:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _write_predictions_csv(predictions, path):
    fieldnames = ["path", "true_label", "pred_label", "confidence"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in predictions:
            writer.writerow({k: row[k] for k in fieldnames})


def _setting_name(config):
    parts = [config.model_name]
    if config.augmentation_strategy:
        parts.append(f"aug={config.augmentation_strategy}")
    elif config.augmentation:
        parts.append("aug=reference")
    if config.use_batchnorm is not None:
        parts.append(f"bn={config.use_batchnorm}")
    if config.dropout is not None:
        parts.append(f"dropout={config.dropout}")
    if config.scheduler_name:
        parts.append(f"scheduler={config.scheduler_name}")
    if config.early_stopping_patience:
        parts.append(f"early_stop={config.early_stopping_patience}")
    if config.weight_decay:
        parts.append(f"wd={config.weight_decay}")
    if config.use_class_weights:
        parts.append("class_weights")
    if config.sampler_strategy:
        parts.append(f"sampler={config.sampler_strategy}")
    return " | ".join(parts)


def run_experiment(config):
    """检查训练参数，准备设备和数据，创建模型，调用 train.fit。
    用验证集选择模型，方案确定后调用 test.evaluate_test 和绘图函数。
    返回可用于 experiments.py 的一条实验记录。
    """
    if config.epochs is None or config.epochs <= 0:
        raise ValueError("请先在 config.py 设置 epochs（5 至 10 轮）")
    if config.learning_rate is None or config.learning_rate <= 0:
        raise ValueError("请先在 config.py 设置 learning_rate")

    os.makedirs(config.output_dir, exist_ok=True)
    device = setup_device_and_seed(config)

    loaders = build_dataloaders(config)
    classes = loaders["classes"]

    model = build_model(config).to(device)
    criterion = build_criterion(config, loaders["train_class_counts"], device)
    optimizer, scheduler = build_optimizer_and_scheduler(model, config)

    print(f"开始训练: {_setting_name(config)}")
    result = fit(
        model,
        loaders["train_loader"],
        loaders["val_loader"],
        criterion,
        optimizer,
        scheduler,
        config,
        device,
    )

    # 方案由验证集确定后，测试集只评一次
    metrics, predictions = evaluate_test(
        result["model"], loaders["test_loader"], criterion, device, classes
    )

    out = config.output_dir
    _write_history_csv(result["history"], os.path.join(out, "history.csv"))
    _write_predictions_csv(predictions, os.path.join(out, "predictions.csv"))
    plot_history(result["history"], os.path.join(out, "history.png"))
    plot_confusion_matrix(metrics["confusion_matrix"], classes,
                          os.path.join(out, "confusion_matrix.png"))
    plot_prediction_examples(predictions, classes,
                             os.path.join(out, "correct_examples.png"), correct=True)
    plot_prediction_examples(predictions, classes,
                             os.path.join(out, "wrong_examples.png"), correct=False)
    torch.save(result["model"].state_dict(), os.path.join(out, "model.pt"))

    summary = {
        "setting": _setting_name(config),
        "model": config.model_name,
        "config": asdict(config),
        "val_accuracy": result["val_accuracy"],
        "best_epoch": result["best_epoch"],
        "test_accuracy": metrics["accuracy"],
        "precision": metrics["precision"],
        "recall": metrics["recall"],
        "macro_f1": metrics["macro_f1"],
        "per_class": metrics["per_class"],
        "confusion_matrix": metrics["confusion_matrix"],
        "parameters": result["parameters"],
        "training_seconds": result["training_seconds"],
        "history": result["history"],
        "classes": classes,
    }
    with open(os.path.join(out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(
        f"测试集 | Accuracy {metrics['accuracy']:.4f} | "
        f"Macro-Precision {metrics['precision']:.4f} | "
        f"Macro-Recall {metrics['recall']:.4f} | "
        f"Macro-F1 {metrics['macro_f1']:.4f}"
    )
    print(f"结果已保存到 {os.path.abspath(out)}")
    return summary


if __name__ == "__main__":
    run_experiment(parse_args())
