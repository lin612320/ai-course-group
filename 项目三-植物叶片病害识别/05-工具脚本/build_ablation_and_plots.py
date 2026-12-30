"""汇总项目三全部实验结果到 outputs/ablation.csv，并生成 2.2 / 2.3.3 / 2.3.4 / 2.4 报告配图。

运行方式（在项目三根目录或本目录均可）：
    python 05-工具脚本/build_ablation_and_plots.py
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

PROJECT_DIR = Path(__file__).resolve().parent.parent
CODE_DIR = PROJECT_DIR / "03-源代码" / "plant_disease_cnn"
OUT_DIR = CODE_DIR / "outputs"
FIG_DIR = PROJECT_DIR / "01-研究报告" / "配图"

sys.path.insert(0, str(CODE_DIR))
from experiments import summarize_results  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

CLASSES = ["angular_leaf_spot", "bean_rust", "healthy"]
CLASS_LABELS_ZH = ["角斑病\n(angular_leaf_spot)", "豆锈病\n(bean_rust)", "健康\n(healthy)"]

ORDERED_RUNS = [
    "task1_baseline",
    "task2_aug_only",
    "ablation_improved_bare",
    "task2_dropout_only",
    "task2_bn_only",
    "task2_improved",
    "ablation_dropout_aug",
    "ablation_bn_aug",
    "task2_improved_aug",
    "task2_improved_leaf",
    "ablation_improved_leaf_step",
    "task3_optimized_noaug",
    "ablation_opt_light",
    "task3_optimized_leaf",
    "ablation_opt_ref_aug",
    "ablation_opt_strong",
    "ablation_opt_step_noaug",
    "task3_sched_step",
    "task3_weighted",
    "task3_sampler",
    "task3_leaf_weighted_rust13",
    "task3_step_weighted",
    "task3_step_sampler",
    "task3_step_weighted_rust13",
    "task3_step_weighted_disease",
    "final_refit",
    "regression_baseline",
]


def load_metrics(name: str) -> dict:
    path = OUT_DIR / name / "metrics.json"
    if not path.is_file():
        raise FileNotFoundError(f"缺少实验结果文件: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def build_ablation_csv() -> dict:
    records = []
    meta = []
    loaded = {}
    for name in ORDERED_RUNS:
        p = OUT_DIR / name / "metrics.json"
        if not p.is_file():
            continue
        m = json.loads(p.read_text(encoding="utf-8"))
        loaded[name] = m
        records.append(m)
        meta.append((name, m))

    base_rows = summarize_results(records)
    rows = []
    for (name, m), base in zip(meta, base_rows):
        pc = m["per_class"]
        h = m["history"]
        stage = m.get("stage", "train_val_test")
        if stage == "refit":
            best_ep = m.get("refit_epochs", "")
            best_tr = m.get("train_accuracy", "")
            last_tr = m.get("train_accuracy", "")
            last_va = ""
        else:
            best_ep = m["best_epoch"]
            best_tr = h[best_ep - 1]["train_accuracy"]
            last_tr = h[-1]["train_accuracy"]
            last_va = h[-1]["val_accuracy"]
        rows.append({
            "run_dir": f"outputs/{name}",
            "stage": stage,
            **base,
            "best_epoch": best_ep,
            "precision": m["precision"],
            "recall": m["recall"],
            "als_recall": pc["angular_leaf_spot"]["recall"],
            "rust_recall": pc["bean_rust"]["recall"],
            "healthy_recall": pc["healthy"]["recall"],
            "als_precision": pc["angular_leaf_spot"]["precision"],
            "rust_precision": pc["bean_rust"]["precision"],
            "healthy_precision": pc["healthy"]["precision"],
            "best_train_acc": best_tr,
            "last_train_acc": last_tr,
            "last_val_acc": last_va,
            "confusion_matrix": json.dumps(m["confusion_matrix"]),
        })

    out_csv = OUT_DIR / "ablation.csv"
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"已生成 {out_csv}（共 {len(rows)} 条记录）")
    return loaded


def plot_cm_on_ax(ax, matrix, title):
    mat = np.asarray(matrix)
    im = ax.imshow(mat, interpolation="nearest", cmap="Blues", vmin=0, vmax=max(42, mat.max()))
    ax.set_xticks(range(3))
    ax.set_yticks(range(3))
    ax.set_xticklabels(["angular_leaf_spot", "bean_rust", "healthy"], rotation=20, ha="right", fontsize=8.5)
    ax.set_yticklabels(["angular_leaf_spot", "bean_rust", "healthy"], fontsize=8.5)
    ax.set_xlabel("Predicted Label", fontsize=9)
    ax.set_ylabel("True Label", fontsize=9)
    ax.set_title(title, fontsize=10)
    thresh = mat.max() / 2.0
    for i in range(3):
        for j in range(3):
            ax.text(
                j, i, str(int(mat[i, j])),
                ha="center", va="center", fontsize=10, fontweight="bold",
                color="white" if mat[i, j] > thresh else "black",
            )
    return im


def plot_task2_curves(loaded: dict):
    series = [
        ("task1_baseline", "SimpleCNN 基线 (无增强)", "#1f77b4", "o", "-"),
        ("task2_aug_only", "SimpleCNN + 参考增强", "#d62728", "s", "-"),
        ("task2_improved", "ImprovedCNN (BN+Drop 0.3)", "#2ca02c", "^", "-"),
        ("task2_improved_aug", "ImprovedCNN + 参考增强", "#ff7f0e", "D", "--"),
        ("task2_bn_only", "ImprovedCNN (仅 BN)", "#9467bd", "v", ":"),
        ("task2_dropout_only", "ImprovedCNN (仅 Dropout)", "#8c564b", "x", ":"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.5))
    for name, label, color, marker, ls in series:
        h = loaded[name]["history"]
        ep = [r["epoch"] for r in h]
        axes[0, 0].plot(ep, [r["train_loss"] for r in h], label=label, color=color, marker=marker, linestyle=ls, linewidth=1.7, markersize=4.5)
        axes[0, 1].plot(ep, [r["val_loss"] for r in h], label=label, color=color, marker=marker, linestyle=ls, linewidth=1.7, markersize=4.5)
        axes[1, 0].plot(ep, [r["train_accuracy"] * 100 for r in h], label=label, color=color, marker=marker, linestyle=ls, linewidth=1.7, markersize=4.5)
        axes[1, 1].plot(ep, [r["val_accuracy"] * 100 for r in h], label=label, color=color, marker=marker, linestyle=ls, linewidth=1.7, markersize=4.5)

    titles = [
        ("训练集损失 (Train Loss)", "Cross-Entropy Loss", None),
        ("验证集损失 (Val Loss)", "Cross-Entropy Loss", None),
        ("训练集准确率 (Train Accuracy)", "Accuracy (%)", (40, 100)),
        ("验证集准确率 (Val Accuracy)", "Accuracy (%)", (40, 90)),
    ]
    for ax, (title, ylabel, ylim) in zip(axes.ravel(), titles):
        ax.set_title(title, fontsize=11)
        ax.set_xlabel("Epoch")
        ax.set_ylabel(ylabel)
        ax.set_xticks(range(1, 9))
        if ylim:
            ax.set_ylim(*ylim)
        ax.grid(alpha=0.3)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.96), ncol=3, fontsize=9.5, frameon=True)
    fig.suptitle("Task 2：基线与各改进方案训练/验证曲线对比（seed=42，8 轮）", fontsize=13, y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.89])
    out = FIG_DIR / "图2.2-1_Task2训练曲线对比.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name}")


def plot_task2_cms(loaded: dict):
    items = [
        ("task1_baseline", "SimpleCNN 基线\nTest 77.34% / F1 77.03%"),
        ("task2_aug_only", "SimpleCNN + 参考增强\nTest 82.03% / F1 82.02%"),
        ("task2_improved", "ImprovedCNN (BN+Drop 0.3)\nTest 78.91% / F1 79.21%"),
        ("task2_improved_aug", "ImprovedCNN + 参考增强\nTest 77.34% / F1 77.42%"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(11, 9.5))
    for ax, (name, title) in zip(axes.ravel(), items):
        plot_cm_on_ax(ax, loaded[name]["confusion_matrix"], title)
    fig.suptitle("Task 2：基线与主要改进方案测试集混淆矩阵对比（计数，未归一化）", fontsize=13, y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = FIG_DIR / "图2.2-2_Task2混淆矩阵对比.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name}")


def plot_wrong_grid(run_name: str, out_name: str, title: str, max_images: int = 9):
    preds_path = OUT_DIR / run_name / "predictions.csv"
    with open(preds_path, encoding="utf-8") as f:
        preds = list(csv.DictReader(f))
    wrong = [p for p in preds if p["true_label"] != p["pred_label"]][:max_images]
    fig, axes = plt.subplots(3, 3, figsize=(10.5, 10.8))
    for ax, item in zip(axes.ravel(), wrong):
        img_path = Path(item["path"])
        if not img_path.is_absolute():
            img_path = CODE_DIR / img_path
        with Image.open(img_path) as img:
            img_small = img.convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
            ax.imshow(img_small)
        ax.axis("off")
        fname = Path(item["path"]).name
        ax.set_title(
            f"{fname}\nTrue: {item['true_label']} | Pred: {item['pred_label']} ({float(item['confidence']):.2f})",
            fontsize=8.2,
        )
    for ax in axes.ravel()[len(wrong):]:
        ax.axis("off")
    fig.suptitle(title, fontsize=12.5, y=0.985)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out = FIG_DIR / out_name
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name} ({out.stat().st_size / 1024:.1f} KB)")


def plot_confusion_weighting(loaded: dict):
    groups = [
        ("task3_optimized_leaf", "Opt+leaf\n(无加权)"),
        ("task3_weighted", "Opt+leaf\n+逆频数权重"),
        ("task3_sampler", "Opt+leaf\n+加权采样"),
        ("task3_leaf_weighted_rust13", "Opt+leaf\n+定向[1,1.3,1]"),
        ("task3_sched_step", "Opt+leaf+Step\n(无加权)"),
        ("task3_step_weighted_rust13", "Opt+leaf+Step\n+定向[1,1.3,1]"),
        ("task3_step_weighted_disease", "Opt+leaf+Step\n+双病[1.15,1.3,1]"),
    ]
    x = np.arange(len(groups))
    w = 0.2
    als = [loaded[k]["per_class"]["angular_leaf_spot"]["recall"] * 100 for k, _ in groups]
    rst = [loaded[k]["per_class"]["bean_rust"]["recall"] * 100 for k, _ in groups]
    hlt = [loaded[k]["per_class"]["healthy"]["recall"] * 100 for k, _ in groups]
    f1 = [loaded[k]["macro_f1"] * 100 for k, _ in groups]

    fig, ax = plt.subplots(figsize=(13, 5.4))
    b1 = ax.bar(x - 1.5 * w, als, w, label="角斑病 Recall (angular_leaf_spot)", color="#4c78a8")
    b2 = ax.bar(x - 0.5 * w, rst, w, label="豆锈病 Recall (bean_rust)", color="#e45756")
    b3 = ax.bar(x + 0.5 * w, hlt, w, label="健康 Recall (healthy)", color="#54a24b")
    b4 = ax.bar(x + 1.5 * w, f1, w, label="测试集 Macro-F1", color="#f58518")

    for bars in (b1, b2, b3, b4):
        for bar in bars:
            val = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, val + 0.8, f"{val:.1f}", ha="center", va="bottom", fontsize=7.5)

    ax.axvline(3.5, color="#888888", linestyle="--", linewidth=1.1)
    ax.text(1.5, 99.5, "无 StepLR 基准组", ha="center", fontsize=9.5, color="#444444")
    ax.text(5.0, 99.5, "叠加 StepLR 组", ha="center", fontsize=9.5, color="#444444")
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in groups], fontsize=9)
    ax.set_ylabel("Percentage (%)")
    ax.set_ylim(35, 108)
    ax.set_title("Task 3.3：易混类别加权与采样对测试集逐类召回率与 Macro-F1 的影响", fontsize=12, pad=28)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.08), ncol=4, fontsize=8.8, frameon=True)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    out = FIG_DIR / "图2-9_易混类别加权与采样逐类召回对比.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name}")


def plot_ablation_summary(loaded: dict):
    left_runs = [
        ("ablation_improved_bare", "Improved 裸网 (无BN/无Drop)"),
        ("task2_dropout_only", "+ 仅 Dropout 0.3"),
        ("ablation_dropout_aug", "+ Dropout + 参考增强"),
        ("task2_bn_only", "+ 仅 BatchNorm"),
        ("ablation_bn_aug", "+ BN + 参考增强"),
        ("task2_improved", "+ BN + Dropout 0.3"),
        ("task2_improved_aug", "+ BN + Dropout + 参考增强"),
        ("task2_improved_leaf", "+ BN + Dropout + leaf 增强"),
        ("ablation_improved_leaf_step", "+ BN + Drop + leaf + StepLR"),
    ]
    right_runs = [
        ("task1_baseline", "SimpleCNN 基线 (2.12M)"),
        ("task2_aug_only", "SimpleCNN + 参考增强 (2.12M)"),
        ("task3_optimized_noaug", "OptimizedCNN 无增强 (89K)"),
        ("ablation_opt_strong", "Optimized + strong 增强"),
        ("ablation_opt_ref_aug", "Optimized + reference 增强"),
        ("ablation_opt_light", "Optimized + light 增强"),
        ("task3_optimized_leaf", "Optimized + leaf 增强"),
        ("ablation_opt_step_noaug", "Optimized + StepLR (无增强)"),
        ("task3_sched_step", "Optimized + leaf + StepLR (最终)"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(15, 6.2))
    for ax, runs, subtitle in (
        (axes[0], left_runs, "左：ImprovedCNN（94K）BN / Dropout / 增强消融"),
        (axes[1], right_runs, "右：增强策略消融与 OptimizedCNN（89K）逐级叠加"),
    ):
        y = np.arange(len(runs))
        h = 0.36
        vals = [loaded[k]["val_accuracy"] * 100 for k, _ in runs]
        tests = [loaded[k]["test_accuracy"] * 100 for k, _ in runs]
        b1 = ax.barh(y - h / 2, vals, h, label="验证集最佳 Accuracy", color="#4c78a8")
        b2 = ax.barh(y + h / 2, tests, h, label="测试集 Accuracy", color="#f58518")
        for bars in (b1, b2):
            for bar in bars:
                w = bar.get_width()
                ax.text(w + 0.4, bar.get_y() + bar.get_height() / 2, f"{w:.2f}%", va="center", fontsize=8)
        ax.set_yticks(y)
        ax.set_yticklabels([lbl for _, lbl in runs], fontsize=8.8)
        ax.invert_yaxis()
        ax.set_xlabel("Accuracy (%)")
        ax.set_xlim(55, 96)
        ax.set_title(subtitle, fontsize=11)
        ax.grid(axis="x", alpha=0.3)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.945), ncol=2, fontsize=9.5, frameon=True)
    fig.suptitle("Task 3.4：关键组件与增强策略消融实验汇总（同机 CPU，seed=42，8 轮）", fontsize=13, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.89])
    out = FIG_DIR / "图2-10_Task3消融实验汇总对比.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name}")


def plot_final_cm(loaded: dict):
    m = loaded["task3_sched_step"]
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    im = plot_cm_on_ax(
        ax,
        m["confusion_matrix"],
        f"最终模型混淆矩阵（OptimizedCNN + leaf + StepLR）\nTest Acc {m['test_accuracy']*100:.2f}% | Macro-F1 {m['macro_f1']*100:.2f}%（计数，未归一化）",
    )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    out = FIG_DIR / "图2-11_最终模型混淆矩阵.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name}")


def plot_refit_panel(loaded: dict):
    m = loaded["final_refit"]
    h = m["history"]
    ep = [r["epoch"] for r in h]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))

    axes[0].plot(ep, [r["train_loss"] for r in h], marker="o", color="#1f77b4", linewidth=2, label="Refit Train (1,167 张)")
    axes[0].set_title("Refit 训练损失曲线", fontsize=11)
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Cross-Entropy Loss")
    axes[0].set_xticks(ep)
    axes[0].grid(alpha=0.3)
    axes[0].legend()

    axes[1].plot(ep, [r["train_accuracy"] * 100 for r in h], marker="s", color="#2ca02c", linewidth=2, label="Refit Train (1,167 张)")
    axes[1].set_title("Refit 训练准确率曲线", fontsize=11)
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy (%)")
    axes[1].set_xticks(ep)
    axes[1].set_ylim(50, 100)
    axes[1].grid(alpha=0.3)
    axes[1].legend()

    im = plot_cm_on_ax(
        axes[2],
        m["confusion_matrix"],
        f"Refit 测试集混淆矩阵（计数，未归一化）\nTest Acc {m['test_accuracy']*100:.2f}% | Macro-F1 {m['macro_f1']*100:.2f}%",
    )
    fig.colorbar(im, ax=axes[2], fraction=0.046, pad=0.04)

    fig.suptitle("Refit/Test 流水结果（基于 outputs/task3_sched_step，train+val=1,167 张固定重训 8 轮）", fontsize=12.5, y=1.01)
    fig.tight_layout()
    out = FIG_DIR / "图2-13_Refit训练曲线与混淆矩阵.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存 {out.name}")


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    loaded = build_ablation_csv()
    plot_task2_curves(loaded)
    plot_task2_cms(loaded)
    plot_wrong_grid(
        "task2_aug_only",
        "图2.2-3_Task2改进模型错分样本.png",
        "Task 2（SimpleCNN + 参考增强）测试集前 9 张错分样本",
    )
    plot_confusion_weighting(loaded)
    plot_ablation_summary(loaded)
    plot_final_cm(loaded)
    plot_wrong_grid(
        "task3_sched_step",
        "图2-12_最终模型错分样本.png",
        "最终模型（OptimizedCNN + leaf + StepLR）测试集前 9 张错分样本",
    )
    plot_refit_panel(loaded)


if __name__ == "__main__":
    main()
