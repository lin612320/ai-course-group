"""绘图框架；图中要有标题、坐标名称、类别名称及图例。"""
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

# Windows 常见中文字体，找不到时回退 DejaVu Sans（图中文字以英文为主）
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def plot_history(history, output_path):
    """绘制训练/验证 loss 与 accuracy 曲线。"""
    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    axes[0].plot(epochs, [row["train_loss"] for row in history], marker="o", label="Train")
    axes[0].plot(epochs, [row["val_loss"] for row in history], marker="s", label="Validation")
    axes[0].set_title("Loss Curve")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Cross-Entropy Loss")
    axes[0].legend()
    axes[0].grid(alpha=0.3)

    axes[1].plot(epochs, [row["train_accuracy"] for row in history], marker="o", label="Train")
    axes[1].plot(epochs, [row["val_accuracy"] for row in history], marker="s", label="Validation")
    axes[1].set_title("Accuracy Curve")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy")
    axes[1].set_ylim(0.0, 1.05)
    axes[1].legend()
    axes[1].grid(alpha=0.3)

    fig.suptitle("Training and Validation History")
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_refit_history(history, output_path):
    """绘制 Refit 阶段（train+val 重训、无验证集）的训练 loss 与 accuracy 曲线。"""
    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    axes[0].plot(epochs, [row["train_loss"] for row in history], marker="o", label="Refit Train")
    axes[0].set_title("Refit Loss Curve")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Cross-Entropy Loss")
    axes[0].legend()
    axes[0].grid(alpha=0.3)

    axes[1].plot(epochs, [row["train_accuracy"] for row in history], marker="o", label="Refit Train")
    axes[1].set_title("Refit Accuracy Curve")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy")
    axes[1].set_ylim(0.0, 1.05)
    axes[1].legend()
    axes[1].grid(alpha=0.3)

    fig.suptitle("Refit Training History (train + val)")
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_confusion_matrix(matrix, class_names, output_path):
    """绘制混淆矩阵（原始计数，未归一化；真实为行、预测为列）。"""
    matrix = np.asarray(matrix)
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    im = ax.imshow(matrix, interpolation="nearest", cmap="Blues")

    ax.set_xticks(range(len(class_names)))
    ax.set_yticks(range(len(class_names)))
    ax.set_xticklabels(class_names, rotation=20, ha="right")
    ax.set_yticklabels(class_names)
    ax.set_xlabel("Predicted Label")
    ax.set_ylabel("True Label")
    ax.set_title("Confusion Matrix (counts, not normalized)")

    threshold = matrix.max() / 2.0 if matrix.size else 0.0
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(
                j, i, str(int(matrix[i, j])),
                ha="center", va="center",
                color="white" if matrix[i, j] > threshold else "black",
            )

    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_prediction_examples(predictions, class_names, output_path,
                             correct=False, max_images=9):
    """读取逐图预测记录，展示正确/错误样本及真实、预测类别。
    优先读取原图；没有对应样本时在图上给出提示。
    """
    selected = [p for p in predictions if (p["true_label"] == p["pred_label"]) == correct]
    selected = selected[:max_images]

    if not selected:
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.axis("off")
        kind = "correct" if correct else "wrong"
        ax.text(0.5, 0.5, f"No {kind} predictions to show.", ha="center", va="center")
        ax.set_title("Prediction Examples")
        fig.savefig(output_path, dpi=200, bbox_inches="tight")
        plt.close(fig)
        return

    cols = min(3, len(selected))
    rows = math.ceil(len(selected) / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4.0 * cols, 4.2 * rows))
    axes = np.atleast_1d(axes).ravel()

    for ax, item in zip(axes, selected):
        with Image.open(item["path"]) as img:
            ax.imshow(img.convert("RGB"))
        ax.axis("off")
        ax.set_title(
            f"True: {item['true_label']}\nPred: {item['pred_label']} ({item['confidence']:.2f})",
            fontsize=10,
        )
    for ax in axes[len(selected):]:
        ax.axis("off")

    kind = "Correct" if correct else "Wrong"
    fig.suptitle(f"{kind} Prediction Examples", fontsize=13)
    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
