"""最终方案：核相加（像素 + 12 方向 HOG + LBP），C=10。

验证集上这条链走下来：
    纯 HOG 线性        0.8768
    +像素（S3）        0.8891   +1.23
    改核级融合         0.9051   +2.83
    再叠 LBP + 12 方向 0.9094   +3.26   ← 最终方案

这里在 8000+2000 共 10000 张上重训，评 2000 张测试集一次。
结果写 results/task3_final/，与前面几轮实验分开存放。

用法（在 svm_project 目录下）：
    python strategy_final_kernel.py
"""
import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.svm import SVC

from config import get_task_config
from data import load_dataset
from strategy_kernel_overlap import build_kernel
from utils import save_table
from visualize import write_evaluation

FINAL_BLOCKS = ["pixels", "hog12", "lbp"]
FINAL_C = 10


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_final"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)

    X = np.concatenate([data.train[0], data.validation[0]])
    y = np.concatenate([data.train[1], data.validation[1]])
    X_test, y_test = data.test
    print(f"重训 {len(y)} 张，测试 {len(y_test)} 张", flush=True)

    K_train, K_test = build_kernel(FINAL_BLOCKS, X, X_test)
    model = SVC(kernel="precomputed", C=FINAL_C).fit(K_train, y)
    prediction = model.predict(K_test)

    accuracy = accuracy_score(y_test, prediction)
    macro_f1 = f1_score(y_test, prediction, average="macro", zero_division=0)
    save_table(cfg.output / "final_test_results.csv", [{
        "model": "最终方案：核相加(像素+HOG12+LBP) C=10",
        "parameters": f"precomputed {FINAL_BLOCKS} C={FINAL_C}",
        "dimensions": int(K_train.shape[0]),
        "accuracy": accuracy, "macro_f1": macro_f1,
    }])
    write_evaluation(cfg.output, "final_kernel_test", prediction, X_test, y_test,
                     data.names, cfg.error_count)
    print(f"\n测试集（2000 张）：准确率 {accuracy:.4f}，Macro-F1 {macro_f1:.4f}")


if __name__ == "__main__":
    main()
