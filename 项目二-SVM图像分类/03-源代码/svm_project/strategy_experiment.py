"""Task 3 自主策略对比：固定数据划分和 SVM 参数，只换特征。

用法（在 svm_project 目录下）：
    python strategy_experiment.py
    python strategy_experiment.py --data-dir "../../06-资源/数据/fashion"

输出 results/task3_strategy/strategy_comparison.csv，三行：
策略前（全局 HOG）、S1 多尺度 HOG、S2 领口区 HOG。
"""
import argparse
from pathlib import Path

import features_task3  # noqa: F401  导入即把两个特征注册进去
from config import get_task_config
from data import load_dataset
from train import validation_candidate
from utils import save_table

# 三组用同一个 C，唯一变量是特征本身
BEFORE = {"feature": "hog", "kernel": "linear", "C": 0.1}
AFTER = [
    ("S1 多尺度 HOG", {"feature": "hog_multiscale", "kernel": "linear", "C": 0.1}),
    ("S2 领口区 HOG", {"feature": "hog_collar", "kernel": "linear", "C": 0.1}),
    ("S3 像素+HOG", {"feature": "pixels_hog", "kernel": "linear", "C": 0.1}),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_strategy"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)  # 同种子、同抽样规则，划分与主线实验一致
    settings = {"dataset": cfg.dataset, "hog": cfg.hog}

    rows = []
    _, _, row = validation_candidate(BEFORE, settings, data.train, data.validation, "策略前：全局 HOG")
    rows.append(row)
    for name, parameters in AFTER:
        _, _, row = validation_candidate(parameters, settings, data.train, data.validation, name)
        rows.append(row)

    save_table(cfg.output / "strategy_comparison.csv", rows)
    print(f"\n{'模型':<18}{'维数':>6}{'准确率':>9}{'Macro-F1':>11}{'耗时':>8}")
    for r in rows:
        print(f"{r['model']:<18}{r['dimensions']:>6}{r['accuracy']:>9.4f}"
              f"{r['macro_f1']:>11.4f}{r['fit_seconds']:>7.1f}s")


if __name__ == "__main__":
    main()
