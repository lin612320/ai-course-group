"""补 Task 2 自主策略（平移增强）的测试集成绩。

李行的报告里做到验证集对比就停了：before 和 shift-aug 在 360 张验证集上都是
0.994444（同样错 2 张），分辨不出来；靠 15 折交叉验证才看出 +0.72 个百分点。
任务书要求锁定方案后在测试集上评一次，这一步补上。

两组共用同一划分、同一 Pipeline（StandardScaler + SVC rbf C=10 gamma=0.01），
唯一差别是训练集要不要做 ±1 像素平移增强。

用法（在 svm_project 目录下）：
    python task2_strategy_test.py
"""
import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from config import get_task_config
from data import load_dataset
from utils import save_table
from visualize import write_evaluation

OFFSETS = [(1, 0), (-1, 0), (0, 1), (0, -1)]
PARAMS = dict(kernel="rbf", C=10, gamma=0.01)


def shift(X, dx, dy):
    """把 8×8 图像整体平移 (dx, dy) 像素，空出的位置补 0。"""
    grid = X.reshape(-1, 8, 8)
    out = np.zeros_like(grid)
    # 目标区域接收源区域：正方向平移时目标从 dx/dy 开始，反方向时目标从 0 开始
    ys_dst = slice(dy, 8) if dy >= 0 else slice(0, 8 + dy)
    ys_src = slice(0, 8 - dy) if dy >= 0 else slice(-dy, 8)
    xs_dst = slice(dx, 8) if dx >= 0 else slice(0, 8 + dx)
    xs_src = slice(0, 8 - dx) if dx >= 0 else slice(-dx, 8)
    out[:, ys_dst, xs_dst] = grid[:, ys_src, xs_src]
    return out.reshape(len(X), -1)


def augment(X, y):
    """原图 + 上下左右各平移 1 像素，样本数变为 5 倍。"""
    return (np.vstack([X] + [shift(X, dx, dy) for dx, dy in OFFSETS]),
            np.concatenate([y] * (len(OFFSETS) + 1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/task2_strategy_test"))
    args = parser.parse_args()

    cfg = get_task_config(2, output=args.output)
    data = load_dataset(cfg)
    X_dev = np.concatenate([data.train[0], data.validation[0]])
    y_dev = np.concatenate([data.train[1], data.validation[1]])
    X_test, y_test = data.test

    rows = []
    for name, train_set in [("before（selected 原样）", (X_dev, y_dev)),
                            ("shift-aug（平移增强）", augment(X_dev, y_dev))]:
        model = make_pipeline(StandardScaler(), SVC(**PARAMS))
        model.fit(*train_set)
        prediction = model.predict(X_test)
        rows.append({
            "model": name,
            "n_train": len(train_set[1]),
            "dimensions": 64,
            "accuracy": accuracy_score(y_test, prediction),
            "macro_f1": f1_score(y_test, prediction, average="macro", zero_division=0),
        })
        write_evaluation(cfg.output, name.split("（")[0].strip() + "_test",
                         prediction, X_test, y_test, data.names, cfg.error_count)
        print(f"{name:<24} 训练 {len(train_set[1]):>5} 张  "
              f"acc {rows[-1]['accuracy']:.6f}  macroF1 {rows[-1]['macro_f1']:.6f}", flush=True)

    save_table(cfg.output / "test_comparison.csv", rows)
    delta = rows[1]["macro_f1"] - rows[0]["macro_f1"]
    print(f"\n测试集上平移增强的 Macro-F1 变化：{delta:+.6f}")


if __name__ == "__main__":
    main()
