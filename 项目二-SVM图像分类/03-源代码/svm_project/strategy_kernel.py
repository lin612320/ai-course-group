"""Task 3 第二轮策略实验里的两组核方法（与 strategy_round2.py 配套）。

    #2  S3 特征 + RBF 核：在 2080 维拼接特征上扫 C 和 gamma
    #6  核相加：像素和 HOG 各自算一个 RBF 核，再相加喂给 precomputed 核的 SVC

#6 存在的理由：拼接后的特征两组尺度差得远（像素 0–1、HOG 是块归一化值），
一个 gamma 没法同时照顾两边。分开算核就能各用各的 gamma。
两个核先按对角均值归一化，否则尺度大的那个会单方面主导。

用法（在 svm_project 目录下）：
    python strategy_kernel.py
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


def score(y_true, y_pred):
    return (accuracy_score(y_true, y_pred),
            f1_score(y_true, y_pred, average="macro", zero_division=0))


def rbf_on_s3(X_train, y_train, X_val, y_val):
    """#2：拼接特征上直接换 RBF 核，扫一个小网格。"""
    Z_train = np.hstack([X_train.reshape(len(X_train), -1), F._hog(X_train, (4, 4))])
    Z_val = np.hstack([X_val.reshape(len(X_val), -1), F._hog(X_val, (4, 4))])
    rows = []
    for C in (1, 10, 100):
        for gamma in ("scale", 0.001, 0.01):
            model = SVC(kernel="rbf", C=C, gamma=gamma).fit(Z_train, y_train)
            acc, f1 = score(y_val, model.predict(Z_val))
            rows.append({"model": f"#2 S3+RBF C={C} gamma={gamma}",
                         "parameters": f"rbf C={C} gamma={gamma}",
                         "dimensions": Z_train.shape[1],
                         "accuracy": acc, "macro_f1": f1, "fit_seconds": np.nan})
            print(f"  C={C:<4} gamma={str(gamma):<6} acc {acc:.4f} macroF1 {f1:.4f}", flush=True)
    return rows


def kernel_sum(X_train, y_train, X_val, y_val):
    """#6：像素核 + HOG 核，各自 gamma、各自归一化后相加。"""
    P_train = X_train.reshape(len(X_train), -1)
    P_val = X_val.reshape(len(X_val), -1)
    H_train = F._hog(X_train, (4, 4))
    H_val = F._hog(X_val, (4, 4))

    def block(A_train, A_val):
        gamma = 1.0 / (A_train.shape[1] * A_train.var())  # 每个模态按自己的尺度取 gamma
        K_train = rbf_kernel(A_train, A_train, gamma=gamma)
        K_val = rbf_kernel(A_val, A_train, gamma=gamma)
        scale = K_train.diagonal().mean()  # 归一化到对角均值 1，防止一方主导
        return (K_train / scale).astype(np.float32), (K_val / scale).astype(np.float32)

    K1_train, K1_val = block(P_train, P_val)
    K2_train, K2_val = block(H_train, H_val)
    K_train = K1_train + K2_train
    K_val = K1_val + K2_val
    del K1_train, K1_val, K2_train, K2_val

    rows = []
    for C in (0.1, 1, 10):
        model = SVC(kernel="precomputed", C=C).fit(K_train, y_train)
        acc, f1 = score(y_val, model.predict(K_val))
        rows.append({"model": f"#6 核相加 C={C}",
                     "parameters": f"precomputed(像素RBF+HOG RBF) C={C}",
                     "dimensions": int(P_train.shape[1] + H_train.shape[1]),
                     "accuracy": acc, "macro_f1": f1, "fit_seconds": np.nan})
        print(f"  核相加 C={C:<5} acc {acc:.4f} macroF1 {f1:.4f}", flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_round2"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)

    print("=== #2 S3 特征 + RBF 核 ===")
    rows = rbf_on_s3(*data.train, *data.validation)
    print("=== #6 核相加 ===")
    rows += kernel_sum(*data.train, *data.validation)

    save_table(cfg.output / "round2_kernel.csv", rows)
    best = max(rows, key=lambda r: r["macro_f1"])
    print(f"\n核方法里最好的一组：{best['model']}  macroF1 {best['macro_f1']:.4f}")


if __name__ == "__main__":
    main()
