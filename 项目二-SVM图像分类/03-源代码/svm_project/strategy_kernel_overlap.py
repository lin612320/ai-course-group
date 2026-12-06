"""核级重叠实验：把符号为正的几项往"核相加"上叠。

单变量结论（验证集 Macro-F1）：
    基准 S3 线性核                 0.8891
    #6 核相加（像素 RBF + HOG RBF）  0.9051   +1.60  ← 唯一显著收益
    #1 +LBP 纹理                   0.8901   +0.10（噪声）
    #4b HOG 12 方向                0.8893   +0.02（噪声）
    #2 S3 上直接 RBF               0.8668   -2.23（单一 gamma 管不了两种尺度）

所以这里只叠 #1 和 #4b 到 #6 上，看能不能继续累积：
    像素+HOG（基准核相加）
    像素+HOG+LBP
    像素+HOG12
    像素+HOG12+LBP

每个模态单独算 RBF 核、各自 gamma（1/(维数×方差)）、各自按对角均值归一化，
再加权相加喂给 kernel="precomputed" 的 SVC。

用法（在 svm_project 目录下）：
    python strategy_kernel_overlap.py
"""
import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.metrics.pairwise import rbf_kernel
from sklearn.svm import SVC

import features_task3 as F
from config import get_task_config
from data import load_dataset
from utils import save_table

BLOCKS = {
    "pixels": lambda X: X.reshape(len(X), -1),
    "hog": lambda X: F._hog(X, (4, 4)),
    "hog12": lambda X: F._hog(X, (4, 4), orientations=12),
    "lbp": lambda X: F._lbp_grid(X),
}

COMBOS = [
    ("核相加：像素+HOG", ["pixels", "hog"]),
    ("核相加+LBP", ["pixels", "hog", "lbp"]),
    ("核相加+12方向", ["pixels", "hog12"]),
    ("核相加+LBP+12方向", ["pixels", "hog12", "lbp"]),
]


def build_kernel(blocks, X_train, X_val):
    """逐块累加，算完一块就释放，避免四个 8000×8000 同时留在内存里。"""
    K_train = np.zeros((len(X_train), len(X_train)), dtype=np.float32)
    K_val = np.zeros((len(X_val), len(X_train)), dtype=np.float32)
    for name in blocks:
        A_train, A_val = BLOCKS[name](X_train), BLOCKS[name](X_val)
        gamma = 1.0 / (A_train.shape[1] * A_train.var())
        k_train = rbf_kernel(A_train, A_train, gamma=gamma)
        k_val = rbf_kernel(A_val, A_train, gamma=gamma)
        scale = k_train.diagonal().mean()  # 归一化到对角均值 1，防止某一方主导
        K_train += (k_train / scale).astype(np.float32)
        K_val += (k_val / scale).astype(np.float32)
        del k_train, k_val, A_train, A_val
    return K_train, K_val


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_overlap"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)
    X_train, y_train = data.train
    X_val, y_val = data.validation

    rows = []
    for label, blocks in COMBOS:
        print(f"=== {label} ===", flush=True)
        K_train, K_val = build_kernel(blocks, X_train, X_val)
        for C in (1, 10):
            model = SVC(kernel="precomputed", C=C).fit(K_train, y_train)
            pred = model.predict(K_val)
            acc = accuracy_score(y_val, pred)
            macro_f1 = f1_score(y_val, pred, average="macro", zero_division=0)
            rows.append({"model": f"{label} C={C}", "parameters": f"precomputed {blocks} C={C}",
                         "dimensions": int(K_train.shape[0]), "accuracy": acc,
                         "macro_f1": macro_f1, "fit_seconds": np.nan})
            print(f"  C={C:<3} acc {acc:.4f} macroF1 {macro_f1:.4f}", flush=True)
        del K_train, K_val

    save_table(cfg.output / "overlap_kernel.csv", rows)
    best = max(rows, key=lambda r: r["macro_f1"])
    print(f"\n最好的一组：{best['model']}  macroF1 {best['macro_f1']:.4f}")


if __name__ == "__main__":
    main()
