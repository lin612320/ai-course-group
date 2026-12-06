"""重复交叉验证选策略：为每个候选策略生成逐折分数、OOF 预测与混淆矩阵。

15 折 = 3 个折种子 × 5 折，共 4,305 次预测，用于在验证集分辨率不足时排序。
逐样本的混淆矩阵与错例图取 seed=42 的那一轮 OOF（1,437 个样本各预测一次），
避免同一张图在三个种子里被重复计数。

用法：
    python tasks/task2_strategy_cv.py --output results/cv_selection
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import get_task_config                    # noqa: E402
from data import load_dataset                         # noqa: E402
from tasks.task2_strategy import augment              # noqa: E402
from utils import save_table, save_json               # noqa: E402
from visualize import write_evaluation                # noqa: E402

SEEDS = [42, 7, 2026]
N_SPLITS = 5
IMAGE_SEED = 42


def structure3(X):
    """孔洞数、上下半区墨量比、笔画粗细；追加在 64 维之后。"""
    out = []
    for row in X:
        g = row.reshape(8, 8)
        inked = g > 8
        labels, count = ndimage.label(~inked)
        border = set(labels[0]) | set(labels[-1]) | set(labels[:, 0]) | set(labels[:, -1])
        holes = sum(1 for k in range(1, count + 1) if k not in border)
        upper, lower = g[:4].sum(), g[4:].sum()
        rows = np.flatnonzero(inked.any(1))
        cols = np.flatnonzero(inked.any(0))
        area = (rows[-1] - rows[0] + 1) * (cols[-1] - cols[0] + 1) if len(rows) else 1
        out.append([holes, upper / (lower + 1e-6), g.sum() / area])
    return np.hstack([X, np.asarray(out, dtype=float)])


def block16(X):
    """8x8 划为 4x4 个 2x2 块取均值，追加 16 维。"""
    g = X.reshape(len(X), 8, 8)
    blocks = g.reshape(len(X), 4, 2, 4, 2).mean(axis=(2, 4))
    return np.hstack([X, blocks.reshape(len(X), -1)])


STRATEGIES = [
    ("01_shift_aug", "平移增强", None, True),
    ("02_structure3", "结构特征", FunctionTransformer(structure3), False),
    ("03_block16", "分块池化", FunctionTransformer(block16), False),
    ("04_before", "不做改动", None, False),
]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "results" / "cv_selection")
    args = parser.parse_args(argv)

    cfg = get_task_config(2, output=args.output)
    data = load_dataset(cfg)
    X = np.vstack([data.train[0], data.validation[0]])
    y = np.concatenate([data.train[1], data.validation[1]])
    print(f"development set: {X.shape}, test set untouched")

    summary_rows = []
    for folder, label, transformer, use_aug in STRATEGIES:
        out = args.output / folder
        scores, fold_rows, oof = [], [], np.empty(len(y), dtype=int)
        for seed in SEEDS:
            folds = StratifiedKFold(N_SPLITS, shuffle=True, random_state=seed)
            for k, (tr, te) in enumerate(folds.split(X, y)):
                Xtr, ytr = X[tr], y[tr]
                if use_aug:
                    Xtr, ytr = augment(Xtr, ytr)
                steps = ([transformer] if transformer is not None else []) + [
                    StandardScaler(), SVC(kernel="rbf", C=10, gamma=0.01)]
                pred = make_pipeline(*steps).fit(Xtr, ytr).predict(X[te])
                scores.append(float((pred == y[te]).mean()))
                fold_rows.append({"seed": seed, "fold": k, "n_test": len(te),
                                  "accuracy": scores[-1],
                                  "errors": int((pred != y[te]).sum())})
                if seed == IMAGE_SEED:
                    oof[te] = pred
        save_table(out / "fold_scores.csv", fold_rows)
        wrong = int((oof != y).sum())
        save_json(out / "summary.json", {
            "strategy": label, "features": transformer is not None,
            "augmentation": use_aug, "seeds": SEEDS, "n_splits": N_SPLITS,
            "n_predictions": len(scores) * len(y),
            "accuracy_mean": float(np.mean(scores)),
            "accuracy_std": float(np.std(scores)),
            "oof_seed": IMAGE_SEED, "oof_accuracy": float((oof == y).mean()),
            "oof_errors": wrong,
            "note": "准确率均值与标准差来自 15 折；混淆矩阵来自 seed=42 的 OOF"})
        write_evaluation(args.output, folder, oof, X, y, data.names, 10)
        save_table(out / "predictions.csv",
                   [{"index": i, "true": int(t), "predicted": int(p)}
                    for i, (t, p) in enumerate(zip(y, oof))])
        np.save(out / "oof_predictions.npy", oof)
        summary_rows.append({
            "folder": folder, "strategy": label,
            "accuracy_mean": round(float(np.mean(scores)), 6),
            "accuracy_std": round(float(np.std(scores)), 6),
            "total_errors": int(round(sum(1 - s for s in scores) * len(y))),
            "oof_errors": wrong})
        print(f"{folder:14s} acc={np.mean(scores):.4f} ± {np.std(scores):.4f} "
              f"oof_errors={wrong}", flush=True)

    save_table(args.output / "cv_strategy_comparison.csv", summary_rows)
    print("saved:", args.output / "cv_strategy_comparison.csv")


if __name__ == "__main__":
    main()
