"""Task 3 第二轮的重叠实验：把单变量里符号为正的几项叠在一起，看收益能不能累积。

单变量结果（验证集 Macro-F1，基准 S3 = 0.8891）：
    基准 S3              0.8891
    #1  +LBP 纹理        0.8901   +0.0010
    #4b HOG 12 方向      0.8893   +0.0002
    #5  Hellinger        0.8779   -0.0111
    #4a HOG L1           0.8746   -0.0145
    #3  数据增强          0.8865   -0.0025

只有 #1 和 #4b 符号为正，所以重叠只叠这两项：LBP 纹理 + 12 方向 HOG。
另外带一组"叠加 + 数据增强"，看看负收益项叠加是不是也继续拖后腿。

用法（在 svm_project 目录下）：
    python strategy_overlap.py
"""
import argparse
from pathlib import Path

import features_task3  # noqa: F401
from config import get_task_config
from data import load_dataset
from strategy_round2 import augment
from train import validation_candidate
from utils import save_table

BASE = {"feature": "pixels_hog", "kernel": "linear", "C": 0.1}

CASES = [
    ("基准：S3", BASE, False),
    ("#1 +LBP", {**BASE, "feature": "pixels_hog_lbp"}, False),
    ("#4b +12 方向", {**BASE, "feature": "pixels_hog_o12"}, False),
    ("#1+#4b 叠加", {**BASE, "feature": "pixels_hog_lbp_o12"}, False),
    ("#1+#4b + 数据增强", {**BASE, "feature": "pixels_hog_lbp_o12"}, True),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_overlap"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)
    settings = {"dataset": cfg.dataset, "hog": cfg.hog}

    rows = []
    for name, parameters, use_aug in CASES:
        train_set = augment(*data.train) if use_aug else data.train
        _, _, row = validation_candidate(parameters, settings, train_set, data.validation, name)
        rows.append(row)
        print(f"{name:<22} 维数 {row['dimensions']:>5}  acc {row['accuracy']:.4f}  "
              f"macroF1 {row['macro_f1']:.4f}  {row['fit_seconds']:.1f}s", flush=True)

    save_table(cfg.output / "overlap_validation.csv", rows)
    base = rows[0]["macro_f1"]
    print(f"\n=== 相对基准（Macro-F1 {base:.4f}） ===")
    for row in rows[1:]:
        print(f"  {row['model']:<22} {row['macro_f1'] - base:+.4f}")


if __name__ == "__main__":
    main()
