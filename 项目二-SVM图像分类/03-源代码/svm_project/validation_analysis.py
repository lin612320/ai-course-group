"""按任务书要求，在验证集上补两组统计。

任务书两处明确写在验证集上做，之前的报告用了测试集，需要改正：
1. 「从验证集选出两组易混淆的服装类别」——用首轮选定方案在验证集上的混淆矩阵选；
2. 「在同一验证集比较采用策略前后的总体准确率和目标类别的混淆情况，分析哪些类别受益、
   哪些类别退步」——逐类 F1 也改为验证集对比。

输出 results/task3_val/：
    confusion_pairs.csv      验证集上的两组易混类别
    confusion_pair_*.png     两对的错分样例（验证集）
    per_class_comparison.csv 首轮方案 vs 最终方案的逐类 F1（验证集）
    final_val/               最终方案在验证集上的分类报告、混淆矩阵、错例

用法（在 svm_project 目录下）：
    python validation_analysis.py
"""
import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.svm import SVC

from config import FASHION_NAMES, get_task_config
from data import load_dataset
from model import build_pipeline
from strategy_kernel_overlap import build_kernel
from utils import save_table
from visualize import plot_confusion_pairs, write_evaluation

HOG = {"feature": "hog", "kernel": "linear", "C": 0.1}
FINAL_BLOCKS = ["pixels", "hog12", "lbp"]
FINAL_C = 10


def per_class(y_true, y_pred):
    return f1_score(y_true, y_pred, labels=np.arange(10), average=None, zero_division=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("../../06-资源/数据/fashion"))
    parser.add_argument("--output", type=Path, default=Path("results/task3_val"))
    args = parser.parse_args()

    cfg = get_task_config(3, data_dir=args.data_dir, output=args.output)
    data = load_dataset(cfg)
    settings = {"dataset": cfg.dataset, "hog": cfg.hog}
    X_train, y_train = data.train
    X_val, y_val = data.validation

    # ---- 首轮选定方案：HOG + 线性核 C=0.1 ----
    model_hog = build_pipeline(HOG, settings)
    model_hog.fit(X_train, y_train)
    pred_hog = model_hog.predict(X_val)

    # ---- 最终方案：像素 + 12 方向 HOG + LBP 的核相加 ----
    K_train, K_val = build_kernel(FINAL_BLOCKS, X_train, X_val)
    model_final = SVC(kernel="precomputed", C=FINAL_C).fit(K_train, y_train)
    pred_final = model_final.predict(K_val)

    # ---- 1. 验证集上的两组易混类别（用锁定前的首轮方案选）----
    cm = confusion_matrix(y_val, pred_hog, labels=np.arange(10))
    pairs = sorted([(int(cm[a, b] + cm[b, a]), a, b)
                    for a in range(10) for b in range(a + 1, 10)], reverse=True)
    rows = []
    for count, a, b in pairs[:2]:
        rows.append({"class_a": FASHION_NAMES[a], "class_b": FASHION_NAMES[b],
                     "both_directions": count,
                     "a_to_b_rate": float(cm[a, b] / sum(y_val == a)),
                     "b_to_a_rate": float(cm[b, a] / sum(y_val == b))})
        print(f"  {FASHION_NAMES[a]} ↔ {FASHION_NAMES[b]}：双向 {count} 张")
    save_table(cfg.output / "confusion_pairs.csv", rows)
    plot_confusion_pairs(cfg.output, pred_hog, X_val, y_val, FASHION_NAMES)

    # ---- 2. 验证集上的逐类对比 ----
    f1_hog, f1_final = per_class(y_val, pred_hog), per_class(y_val, pred_final)
    table = [{"类别": FASHION_NAMES[k], "首轮HOG_C0.1": float(f1_hog[k]),
              "最终核相加": float(f1_final[k]), "变化": float(f1_final[k] - f1_hog[k])}
             for k in range(10)]
    table.sort(key=lambda r: r["变化"], reverse=True)
    save_table(cfg.output / "per_class_comparison.csv", table)
    print("\n=== 验证集逐类 F1（首轮 HOG → 最终核相加）===")
    for r in table:
        print(f"  {r['类别']:<12} {r['首轮HOG_C0.1']:.4f} → {r['最终核相加']:.4f}  {r['变化']:+.4f}")

    macro_hog = float(np.mean(f1_hog))
    macro_final = float(np.mean(f1_final))
    print(f"\n  macro avg      {macro_hog:.4f} → {macro_final:.4f}  {macro_final - macro_hog:+.4f}")

    # ---- 最终方案在验证集上的评价图 ----
    write_evaluation(cfg.output, "final_val", pred_final, X_val, y_val, FASHION_NAMES, cfg.error_count)


if __name__ == "__main__":
    main()
