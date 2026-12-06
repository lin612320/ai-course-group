"""Task 2 自主策略：训练集平移增强（shift-aug）。

背景：selected 方案（RBF, C=10, gamma=0.01, 标准化）在验证集只剩 2 个错分，
且两例的墨量都沿左上—右下偏移。对训练集追加 ±1 像素的平移副本，
让模型见过位置偏移的书写变异。其余设置一律不动。

独立脚本：不修改公共模块。validate 产出前后对比与可视化；
refit/test 的语义与官方流水一致（测试阶段不拟合、只评一次）。
待组长在 train.py 增加增强钩子后，可并入官方三阶段流水。

用法：
    python tasks/task2_strategy.py --stage validate
    python tasks/task2_strategy.py --stage refit
    python tasks/task2_strategy.py --stage test
"""
import argparse
import sys
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import get_task_config                      # noqa: E402
from data import load_dataset                           # noqa: E402
from utils import (metric_row, save_table, save_json, read_json,   # noqa: E402
                   json_digest, file_digest)
from visualize import write_evaluation                  # noqa: E402

# selected_config.json 中乙选出的最优组合；策略不改动其中任何一项
SELECTED = {"kernel": "rbf", "C": 10, "gamma": 0.01, "standardize": True, "pca": None}
OFFSETS = [(1, 0), (-1, 0), (0, 1), (0, -1)]
SCHEMA = 1


def build_pipeline():
    return make_pipeline(StandardScaler(),
                         SVC(kernel=SELECTED["kernel"], C=SELECTED["C"],
                             gamma=SELECTED["gamma"]))


def shift(X, dx, dy):
    """把 8x8 图像整体平移 (dx, dy) 像素，空出的位置补 0。"""
    g = X.reshape(-1, 8, 8)
    out = np.zeros_like(g)
    xs0, xs1 = max(0, dx), 8 + min(0, dx)
    ys0, ys1 = max(0, dy), 8 + min(0, dy)
    out[:, ys0:ys1, xs0:xs1] = g[:, ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out.reshape(len(X), -1)


def augment(X, y):
    """原图 + 上下左右各平移 1 像素，样本数变为 5 倍。"""
    return (np.vstack([X] + [shift(X, dx, dy) for dx, dy in OFFSETS]),
            np.concatenate([y] * (len(OFFSETS) + 1)))


def fit_timed(X, y):
    start = time.perf_counter()
    model = build_pipeline().fit(X, y)
    return model, time.perf_counter() - start


def validate(cfg, data):
    X, y = data.train
    Xv, yv = data.validation
    rows = []
    experiments = [("before", X, y), ("shift-aug", *augment(X, y))]
    for name, Xtr, ytr in experiments:
        model, seconds = fit_timed(Xtr, ytr)
        prediction = model.predict(Xv)
        row = metric_row(yv, prediction, name, seconds, {"strategy": name},
                         model.steps[-1][1].n_features_in_)
        row["n_train"] = int(len(ytr))
        rows.append(row)
        write_evaluation(cfg.output, f"{name}_validation", prediction,
                         Xv, yv, data.names, 10)
        errors = {}
        for t, p in zip(yv, prediction):
            if t != p:
                errors[(int(t), int(p))] = errors.get((int(t), int(p)), 0) + 1
        print(f"{name:9s} n_train={len(ytr):5d} acc={row['accuracy']:.6f} "
              f"errors={sum(errors.values())} {errors}")
    save_table(cfg.output / "validation_comparison.csv", rows)
    save_json(cfg.output / "strategy_config.json", {
        "schema_version": SCHEMA, "task": cfg.task, "dataset": cfg.dataset,
        "data_fingerprint": data.signature, "base_parameters": SELECTED,
        "strategy": "shift-aug", "offsets": OFFSETS,
        "note": "其余设置与 selected 完全一致，仅训练集追加平移副本"})
    print("Validation complete. Next: --stage refit, then --stage test")


def refit(cfg, data):
    config = read_json(cfg.output / "strategy_config.json")
    if config.get("schema_version") != SCHEMA:
        raise ValueError("策略配置版本不兼容，请重新运行 validate")
    if config["data_fingerprint"] != data.signature:
        raise ValueError("当前数据与验证阶段不一致，不能继续重训")
    X = np.concatenate([data.train[0], data.validation[0]])
    y = np.concatenate([data.train[1], data.validation[1]])
    X, y = augment(X, y)                       # 1437 -> 7185
    model, seconds = fit_timed(X, y)
    folder = cfg.output / "models"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "shift_aug.joblib"
    joblib.dump(model, path)
    record = {"model": "shift_aug", "file": path.relative_to(cfg.output).as_posix(),
              "sha256": file_digest(path), "parameters": SELECTED,
              "dimensions": int(model.steps[-1][1].n_features_in_),
              "fit_seconds": seconds, "n_train": int(len(y))}
    save_json(cfg.output / "refit_manifest.json", {
        "schema_version": SCHEMA, "task": cfg.task, "dataset": cfg.dataset,
        "data_fingerprint": data.signature,
        "selection_digest": json_digest(config),
        "models": [record]})
    save_table(cfg.output / "refit_summary.csv", [record])
    print(f"Refit complete: n_train={len(y)}, {seconds:.3f}s. Test data not evaluated.")


def test(cfg, data):
    manifest = read_json(cfg.output / "refit_manifest.json")
    if manifest.get("schema_version") != SCHEMA:
        raise ValueError("重训记录版本不兼容，请重新运行 refit")
    if manifest["data_fingerprint"] != data.signature:
        raise ValueError("当前数据与模型训练时不一致")
    if json_digest(read_json(cfg.output / "strategy_config.json")) != manifest["selection_digest"]:
        raise ValueError("策略配置在重训后发生改变，请重新 refit")
    X, y = data.test
    rows = []
    for record in manifest["models"]:
        path = (cfg.output / record["file"]).resolve()
        if not path.is_relative_to((cfg.output / "models").resolve()):
            raise ValueError("模型路径必须位于本实验的 models 目录")
        if file_digest(path) != record["sha256"]:
            raise ValueError("模型文件与重训记录不一致，请重新 refit")
        model = joblib.load(path)             # 仅加载，绝不调用 fit
        prediction = model.predict(X)
        rows.append(metric_row(y, prediction, record["model"],
                               record["fit_seconds"], record["parameters"],
                               record["dimensions"]))
        write_evaluation(cfg.output, record["model"] + "_test", prediction,
                         X, y, data.names, 10)
    save_table(cfg.output / "test_results.csv", rows)
    print("Test complete:", cfg.output / "test_results.csv")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["validate", "refit", "test"],
                        default="validate")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "results" / "task2_strategy")
    args = parser.parse_args(argv)
    cfg = get_task_config(2, output=args.output)
    data = load_dataset(cfg)
    {"validate": validate, "refit": refit, "test": test}[args.stage](cfg, data)


if __name__ == "__main__":
    main()
