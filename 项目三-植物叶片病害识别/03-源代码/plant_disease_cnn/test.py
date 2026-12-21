"""由 main.py 调用。复用 train.evaluate，无需额外命令行入口。"""
import numpy as np
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from train import evaluate


def compute_metrics(y_true, y_pred, class_names):
    """返回 accuracy、precision、recall、macro_f1、confusion_matrix 和 per_class。
    明确精确率、召回率的平均方式。矩阵按类别编号排列，真实为行、预测为列。
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    labels = list(range(len(class_names)))

    accuracy = float((y_true == y_pred).mean()) if len(y_true) else 0.0
    # 统一采用宏平均：每个类别等权，不受类别样本数不均衡影响
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="macro", zero_division=0
    )
    per_precision, per_recall, per_f1, per_support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average=None, zero_division=0
    )
    matrix = confusion_matrix(y_true, y_pred, labels=labels)

    per_class = {}
    for i, name in enumerate(class_names):
        per_class[name] = {
            "precision": float(per_precision[i]),
            "recall": float(per_recall[i]),
            "f1": float(per_f1[i]),
            "support": int(per_support[i]),
        }

    return {
        "accuracy": accuracy,
        "precision": float(precision),
        "recall": float(recall),
        "macro_f1": float(f1),
        "confusion_matrix": matrix.tolist(),
        "per_class": per_class,
    }


def evaluate_test(model, test_loader, criterion, device, class_names):
    """调用 evaluate 和 compute_metrics，返回 (metrics, predictions)。
    predictions 为逐图记录列表，每条含 path、true_label、pred_label、confidence。
    使用未打乱的测试集对齐图像路径，供 visualize.py 使用。
    """
    result = evaluate(model, test_loader, criterion, device)
    metrics = compute_metrics(result["y_true"], result["y_pred"], class_names)

    dataset = test_loader.dataset
    samples = getattr(dataset, "samples", None)
    if samples is None:
        raise ValueError("测试集 DataLoader 需基于 ImageFolder 且不打乱，才能对齐图像路径")
    if len(samples) != len(result["y_true"]):
        raise ValueError("测试集样本数与预测结果数量不一致")

    predictions = []
    for i, (path, _) in enumerate(samples):
        true_idx = int(result["y_true"][i])
        pred_idx = int(result["y_pred"][i])
        predictions.append({
            "path": path,
            "true_label": class_names[true_idx],
            "pred_label": class_names[pred_idx],
            "confidence": float(result["y_prob"][i][pred_idx]),
        })

    return metrics, predictions
