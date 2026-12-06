"""Task 3 第二轮策略实验：六组单变量对照里偏"特征/数据"的四组。

每组的基准都是 S3（像素 784 + HOG 1296，线性核 C=0.1），只改一处：
    基准    S3 像素+HOG
    #1      再加 LBP 纹理直方图            （加信息）
    #3      训练集做水平翻转 + ±2 像素平移   （加样本）
    #4a     HOG 块归一化 L2-Hys 换成 L1     （调参数）
    #4b     HOG 方向数 9 换成 12            （调参数）
    #5      HOG 直方图开方，等价 Hellinger 核（换度量）

核方法两组（#2 RBF 核、#6 核相加）在 strategy_kernel.py，那边要自己拼核矩阵。

用法（在 svm_project 目录下）：
    python strategy_round2.py
"""
import argparse
from pathlib import Path

import numpy as np

import features_task3  # noqa: F401  导入即注册特征
from config import get_task_config
from data import load_dataset
from train import validation_candidate
from utils import save_table

BASE = {"feature": "pixels_hog", "kernel": "linear", "C": 0.1}


def variant(feature):
    """只换特征名，其余参数照抄基准。"""
    return {**BASE, "feature": feature}


CASES = [
    ("基准：S3 像素+HOG", BASE, False),
    ("#1 +LBP 纹理", variant("pixels_hog_lbp"), False),
    ("#4a HOG L1 归一化", variant("pixels_hog_l1"), False),
    ("#4b HOG 12 方向", variant("pixels_hog_o12"), False),
    ("#5 Hellinger（HOG 开方）", variant("pixels_hog_sqrt"), False),
    ("#3 数据增强", BASE, True),
]


def augment(X, y):
    """水平翻转 + 左右各平移 2 像素，训练集变 4 倍。

    平移用 np.roll，边缘会绕回到另一侧。28×28 的服装图四周基本是黑底，
    绕回来的两列也落在黑色区域，可以接受；不追求严谨的补边。
    """
    flipped = X[:, :, ::-1]
    return (np.concatenate([X, flipped, np.roll(X, 2, axis=2), np.roll(X, -2, axis=2)]),
            np.tile(y, 4))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_round2"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)
    settings = {"dataset": cfg.dataset, "hog": cfg.hog}
    X_train, y_train = data.train

    rows = []
    for name, parameters, use_aug in CASES:
        train_set = augment(X_train, y_train) if use_aug else data.train
        _, _, row = validation_candidate(parameters, settings, train_set, data.validation, name)
        rows.append(row)
        print(f"{name:<24} 维数 {row['dimensions']:>5}  acc {row['accuracy']:.4f}  "
              f"macroF1 {row['macro_f1']:.4f}  {row['fit_seconds']:.1f}s", flush=True)

    save_table(cfg.output / "round2_validation.csv", rows)

    base = rows[0]["macro_f1"]
    print(f"\n=== 相对基准（Macro-F1 {base:.4f}）的变化 ===")
    for row in rows[1:]:
        delta = row["macro_f1"] - base
        flag = "正收益" if delta > 0 else "无收益"
        print(f"  {row['model']:<24} {delta:+.4f}  {flag}")


if __name__ == "__main__":
    main()
