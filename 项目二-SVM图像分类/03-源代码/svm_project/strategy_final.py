"""Task 3 策略方案的收尾评估。

两件事：
1. 验证集上逐类对比"策略前（全局 HOG）"与"S3 像素+HOG"，看哪些类别受益、哪些退步；
2. 把 S3 定为最终方案，在 8000+2000 上重训，再评 2000 张测试集一次。

结果写进 results/task3_strategy/，与主线的 results/task3/ 分开存放：
主线那套是未采用策略的方案（测试 0.8820），这里是对照与最终方案。
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

import features_task3  # noqa: F401  导入即注册特征
from config import FASHION_NAMES, get_task_config
from data import load_dataset
from model import build_pipeline
from train import fit_model, validation_candidate
from utils import save_table
from visualize import write_evaluation

# 两组只差特征这一个变量
BEFORE = {"feature": "hog", "kernel": "linear", "C": 0.1}
AFTER = {"feature": "pixels_hog", "kernel": "linear", "C": 0.1}


def per_class_f1(y_true, y_pred):
    return f1_score(y_true, y_pred, labels=np.arange(10), average=None, zero_division=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_strategy"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)
    settings = {"dataset": cfg.dataset, "hog": cfg.hog}

    # ---- 1. 验证集：整体 + 逐类 ----
    rows, class_rows = [], []
    for name, parameters in [("策略前（全局 HOG）", BEFORE), ("S3 像素+HOG", AFTER)]:
        _, prediction, row = validation_candidate(
            parameters, settings, data.train, data.validation, name)
        rows.append(row)
        for k, f1 in enumerate(per_class_f1(data.validation[1], prediction)):
            class_rows.append({"model": name, "class": k, "label": FASHION_NAMES[k], "f1": float(f1)})

    save_table(cfg.output / "strategy_comparison.csv", rows)
    table = pd.DataFrame(class_rows).pivot(index="label", columns="model", values="f1")
    table["变化"] = table["S3 像素+HOG"] - table["策略前（全局 HOG）"]
    table = table.sort_values("变化", ascending=False).round(4)
    table.to_csv(cfg.output / "strategy_per_class.csv", encoding="utf-8-sig")

    print("=== 验证集逐类 F1 ===")
    print(table.to_string())
    gained = table.head(3).index.tolist()
    lost = table.tail(3).index.tolist()
    print(f"\n受益最多：{', '.join(gained)}")
    print(f"退步最多：{', '.join(lost)}")

    # ---- 2. 测试集：S3 重训后评一次 ----
    X = np.concatenate([data.train[0], data.validation[0]])
    y = np.concatenate([data.train[1], data.validation[1]])
    model = build_pipeline(AFTER, settings)
    seconds = fit_model(model, X, y)
    prediction = model.predict(data.test[0])
    write_evaluation(cfg.output, "S3_test", prediction, data.test[0], data.test[1],
                     data.names, cfg.error_count)
    save_table(cfg.output / "S3_test_results.csv", [{
        "model": "S3 像素+HOG（10000 张重训）",
        "parameters": str(AFTER),
        "dimensions": int(model.steps[-1][1].n_features_in_),
        "accuracy": float((prediction == data.test[1]).mean()),
        "macro_f1": float(f1_score(data.test[1], prediction, average="macro", zero_division=0)),
        "fit_seconds": seconds,
    }])
    print(f"\n测试集（2000 张）：准确率 {(prediction == data.test[1]).mean():.4f}，"
          f"Macro-F1 {f1_score(data.test[1], prediction, average='macro', zero_division=0):.4f}")


if __name__ == "__main__":
    main()
