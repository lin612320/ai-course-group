"""从这里组织一次实验。默认读取 config.py 的 Config()，也可用命令行参数覆盖，
便于不同成员把各自的实验写进命令、落到独立 --output 目录，避免改公共默认值。
"""
import argparse
import csv
import json
import os
import random
from dataclasses import asdict, fields, replace

import numpy as np
import torch

from config import Config
from data import build_dataloaders, build_refit_dataloaders
from models import build_model
from test import evaluate_test
from train import build_criterion, build_optimizer_and_scheduler, fit, refit_model
from visualize import (
    plot_confusion_matrix,
    plot_history,
    plot_prediction_examples,
    plot_refit_history,
)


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
    parser.add_argument(
        "--class-weight-values", default=None,
        help="显式指定类别权重（逗号分隔，按 classes 字母序，如 1.0,1.3,1.0）",
    )
    parser.add_argument("--sampler", choices=["weighted", "oversample"], default=None)
    parser.add_argument("--no-batchnorm", action="store_true", help="ImprovedCNN 关闭 BatchNorm")
    parser.add_argument("--dropout", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--device", default=None)
    parser.add_argument(
        "--refit-from", default=None,
        help="Refit/Test：指向已选模运行目录（含 metrics.json），固定其配置在 train+val 上重训，再只在测试集评估一次",
    )
    parser.add_argument(
        "--refit-epochs", type=int, default=None,
        help="Refit 轮数；默认沿用源运行的最佳轮次 best_epoch",
    )

    args = parser.parse_args(argv)
    overrides = {}
    for key in (
        "data_dir", "output", "model", "aug_strategy", "epochs", "lr",
        "batch_size", "optimizer", "scheduler", "weight_decay", "dropout",
        "seed", "device", "refit_from", "refit_epochs",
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
    if args.class_weight_values is not None:
        try:
            values = [float(x.strip()) for x in args.class_weight_values.split(",") if x.strip()]
        except ValueError as exc:
            raise ValueError(
                f"--class-weight-values 需为逗号分隔的正数，当前为 {args.class_weight_values!r}"
            ) from exc
        overrides["class_weight_values"] = values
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


def _write_refit_history_csv(history, path):
    fieldnames = ["epoch", "train_loss", "train_accuracy", "lr"]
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
    if config.class_weight_values:
        w_str = ",".join(f"{w:g}" for w in config.class_weight_values)
        parts.append(f"class_weights={w_str}")
    elif config.use_class_weights:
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


def _load_selection_summary(source_dir):
    """读取选模运行的 metrics.json，并拒绝把 refit 结果再次作为 refit 源。"""
    metrics_path = os.path.join(source_dir, "metrics.json")
    if not os.path.isfile(metrics_path):
        raise FileNotFoundError(
            f"找不到源运行的 metrics.json: {metrics_path}。"
            "请先把 --refit-from 指向主流程（train/val 选模）的输出目录。"
        )
    with open(metrics_path, encoding="utf-8") as f:
        summary = json.load(f)
    if summary.get("stage") == "refit":
        raise ValueError(
            f"源目录 {source_dir} 已经是 refit 结果，请指向最初的训练/验证选模输出目录。"
        )
    if "config" not in summary or not isinstance(summary["config"], dict):
        raise ValueError(f"源运行的 metrics.json 缺少 config 字段: {metrics_path}")
    return summary


def _config_from_summary(summary):
    """按当前 Config 字段过滤源 metrics.json 中的配置，兼容旧版本输出。"""
    raw_config = summary["config"]
    known_fields = {f.name for f in fields(Config)}
    unknown = sorted(set(raw_config) - known_fields)
    if unknown:
        print(f"忽略源配置中当前版本不支持的字段: {unknown}")
    return replace(Config(), **{k: v for k, v in raw_config.items() if k in known_fields})


def _resolve_refit_output(config, source_dir):
    """未显式指定 --output 时默认写到 <源目录>/refit；禁止覆盖源选模结果。"""
    output_dir = config.output_dir
    if not output_dir or output_dir == Config().output_dir:
        output_dir = os.path.join(source_dir, "refit")
    if os.path.abspath(output_dir) == os.path.abspath(source_dir):
        raise ValueError("Refit 输出目录不能与源选模目录相同，请另指定 --output。")
    return output_dir


def run_refit(config):
    """Refit/Test 流程：读取已选模运行的 metrics.json，固定其模型结构与超参数，
    按 best_epoch（或 --refit-epochs）在 train+val 上重训，再在测试集上只评一次。
    输出文件与主流程同名（8 件套），metrics.json 中 stage=refit 并保留 selection 摘要。
    """
    source_dir = config.refit_from
    if not source_dir:
        raise ValueError("run_refit 需要 config.refit_from 指向已选模运行的输出目录")

    source_summary = _load_selection_summary(source_dir)
    source_config = _config_from_summary(source_summary)

    epochs = config.refit_epochs
    if epochs is None:
        epochs = source_summary.get("best_epoch") or source_config.epochs
    if epochs is None or epochs <= 0:
        raise ValueError(f"无法确定 Refit 轮数: {epochs!r}")

    output_dir = _resolve_refit_output(config, source_dir)
    os.makedirs(output_dir, exist_ok=True)

    # 数据位置以本次命令为准；若默认路径不存在则回退到源运行记录的位置
    data_dir = config.data_dir
    if not os.path.isdir(data_dir) and os.path.isdir(source_config.data_dir):
        data_dir = source_config.data_dir

    refit_config = replace(
        source_config,
        data_dir=data_dir,
        output_dir=output_dir,
        epochs=int(epochs),
        early_stopping_patience=None,
        refit_from=None,
        refit_epochs=None,
    )
    if config.device is not None:
        refit_config.device = config.device
    if refit_config.scheduler_name == "plateau":
        print("Refit 阶段没有验证集，ReduceLROnPlateau 不适用，改为恒定学习率。")
        refit_config.scheduler_name = None

    device = setup_device_and_seed(refit_config)
    loaders = build_refit_dataloaders(refit_config)
    classes = loaders["classes"]

    model = build_model(refit_config).to(device)
    criterion = build_criterion(refit_config, loaders["refit_class_counts"], device)
    optimizer, scheduler = build_optimizer_and_scheduler(model, refit_config)

    print(
        f"开始 Refit: 源运行 {os.path.normpath(source_dir)}，"
        f"固定 {epochs} 轮，设置 {_setting_name(refit_config)}"
    )
    result = refit_model(
        model,
        loaders["refit_loader"],
        criterion,
        optimizer,
        scheduler,
        refit_config,
        device,
        epochs=epochs,
    )

    # train+val 重训完成后再在测试集上评估，且只评这一次
    metrics, predictions = evaluate_test(
        result["model"], loaders["test_loader"], criterion, device, classes
    )

    _write_refit_history_csv(result["history"], os.path.join(output_dir, "history.csv"))
    _write_predictions_csv(predictions, os.path.join(output_dir, "predictions.csv"))
    plot_refit_history(result["history"], os.path.join(output_dir, "history.png"))
    plot_confusion_matrix(
        metrics["confusion_matrix"], classes,
        os.path.join(output_dir, "confusion_matrix.png"),
    )
    plot_prediction_examples(
        predictions, classes, os.path.join(output_dir, "correct_examples.png"), correct=True
    )
    plot_prediction_examples(
        predictions, classes, os.path.join(output_dir, "wrong_examples.png"), correct=False
    )
    torch.save(result["model"].state_dict(), os.path.join(output_dir, "model.pt"))

    summary = {
        "stage": "refit",
        "setting": _setting_name(refit_config),
        "model": refit_config.model_name,
        "config": asdict(refit_config),
        "source_run": os.path.normpath(source_dir),
        "val_accuracy": source_summary.get("val_accuracy"),
        "best_epoch": source_summary.get("best_epoch"),
        "selection": {
            "output_dir": os.path.normpath(source_dir),
            "val_accuracy": source_summary.get("val_accuracy"),
            "best_epoch": source_summary.get("best_epoch"),
            "test_accuracy": source_summary.get("test_accuracy"),
            "macro_f1": source_summary.get("macro_f1"),
        },
        "refit_epochs": result["epochs"],
        "refit_size": loaders["refit_size"],
        "refit_class_counts": loaders["refit_class_counts"],
        "test_size": loaders["test_size"],
        "train_accuracy": result["train_accuracy"],
        "train_loss": result["train_loss"],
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
    with open(os.path.join(output_dir, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(
        f"Refit 测试集 | Accuracy {metrics['accuracy']:.4f} | "
        f"Macro-Precision {metrics['precision']:.4f} | "
        f"Macro-Recall {metrics['recall']:.4f} | "
        f"Macro-F1 {metrics['macro_f1']:.4f}"
    )
    print(f"Refit 结果已保存到 {os.path.abspath(output_dir)}")
    return summary


def run(config):
    """根据配置进入普通训练/验证/测试流程，或进入 Refit/Test 流程。"""
    if config.refit_from:
        return run_refit(config)
    return run_experiment(config)


if __name__ == "__main__":
    run(parse_args())
