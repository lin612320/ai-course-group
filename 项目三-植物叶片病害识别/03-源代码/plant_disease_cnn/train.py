"""训练与通用评估。文档仅提供类别加权损失的示例代码。"""
import copy
import time

import numpy as np
import torch
import torch.nn as nn


def reference_weighted_loss(device):
    """【文档参考代码】示例权重，不是根据Beans数据验证后的最优值。
    顺序必须对应train_dataset.classes，不得直接假定中文介绍中的类别顺序。
    """
    class_weights = torch.tensor([1.0, 1.3, 1.2]).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    return criterion


def count_parameters(model):
    """可训练参数总数。"""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def build_criterion(config, train_class_counts, device):
    """基线使用交叉熵，直接输入 logits。Task 3 可按实际类别顺序设计加权方案。"""
    custom_weights = getattr(config, "class_weight_values", None)
    if custom_weights is not None:
        if len(custom_weights) != len(train_class_counts):
            raise ValueError(
                f"自定义类别权重长度 ({len(custom_weights)}) 与类别数 ({len(train_class_counts)}) 不一致"
            )
        weights = torch.tensor(custom_weights, dtype=torch.float32)
        if (weights <= 0).any():
            raise ValueError(f"自定义类别权重必须全为正数: {custom_weights}")
        weights = weights / weights.mean()
        print(
            f"自定义类别权重（原始 {list(custom_weights)}，归一化后按 classes 顺序）: "
            f"{weights.tolist()}"
        )
        return nn.CrossEntropyLoss(weight=weights.to(device))

    if not config.use_class_weights:
        return nn.CrossEntropyLoss()

    counts = torch.tensor(train_class_counts, dtype=torch.float32)
    if (counts <= 0).any():
        raise ValueError(f"训练集类别频数异常: {train_class_counts}")
    # 逆类别频数，归一化到均值为 1，避免改变整体损失尺度
    weights = counts.sum() / (len(counts) * counts)
    weights = weights / weights.mean()
    print(f"类别权重（按 classes 顺序）: {weights.tolist()}")
    return nn.CrossEntropyLoss(weight=weights.to(device))


def build_optimizer_and_scheduler(model, config):
    """返回 (optimizer, scheduler)。基线使用 Adam，未选用调度器时返回 (optimizer, None)。"""
    name = config.optimizer_name.lower()
    lr = config.learning_rate
    wd = config.weight_decay

    if name == "adam":
        optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=wd)
    elif name == "adamw":
        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)
    elif name == "sgd":
        optimizer = torch.optim.SGD(model.parameters(), lr=lr, momentum=0.9, weight_decay=wd)
    elif name == "rmsprop":
        optimizer = torch.optim.RMSprop(model.parameters(), lr=lr, weight_decay=wd)
    else:
        raise ValueError(f"未知的优化器: {config.optimizer_name!r}")

    scheduler_name = config.scheduler_name
    if scheduler_name is None:
        scheduler = None
    elif scheduler_name == "step":
        scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=3, gamma=0.5)
    elif scheduler_name == "cosine":
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=max(1, config.epochs or 1)
        )
    elif scheduler_name == "plateau":
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode="max", factor=0.5, patience=2
        )
    else:
        raise ValueError(f"未知的调度器: {scheduler_name!r}")
    return optimizer, scheduler


def train_one_epoch(model, loader, criterion, optimizer, device):
    """切换到训练模式并更新参数。返回含 loss、accuracy 的字典。"""
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()
        logits = model(images)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        running_loss += loss.item() * batch_size
        correct += (logits.argmax(dim=1) == labels).sum().item()
        total += batch_size

    return {
        "loss": running_loss / max(total, 1),
        "accuracy": correct / max(total, 1),
    }


@torch.no_grad()
def evaluate(model, loader, criterion, device):
    """验证与测试共用。使用评估模式，关闭梯度，返回含 loss、accuracy、
    y_true、y_pred、y_prob 的字典，保留样本顺序。"""
    model.eval()
    running_loss = 0.0
    total = 0
    y_true = []
    y_pred = []
    y_prob = []

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)

        logits = model(images)
        loss = criterion(logits, labels)
        probs = torch.softmax(logits, dim=1)

        batch_size = labels.size(0)
        running_loss += loss.item() * batch_size
        total += batch_size
        y_true.extend(labels.cpu().tolist())
        y_pred.extend(logits.argmax(dim=1).cpu().tolist())
        y_prob.append(probs.cpu().numpy())

    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    y_prob = np.concatenate(y_prob, axis=0) if y_prob else np.zeros((0, 0))
    accuracy = float((y_true == y_pred).mean()) if total else 0.0

    return {
        "loss": running_loss / max(total, 1),
        "accuracy": accuracy,
        "y_true": y_true,
        "y_pred": y_pred,
        "y_prob": y_prob,
    }


def fit(model, train_loader, val_loader, criterion, optimizer, scheduler, config, device):
    """逐轮调用 train_one_epoch 和 evaluate，记录训练耗时与参数量。
    history 每轮保存 epoch、train_loss、val_loss、train_accuracy、val_accuracy。
    返回含 model、history、val_accuracy、training_seconds、parameters 的字典。
    返回模型与 val_accuracy 应对应同一轮，勿用测试集挑选模型。
    """
    start_time = time.perf_counter()
    history = []
    best_val_accuracy = -1.0
    best_state = None
    best_epoch = 0
    epochs_without_improvement = 0
    patience = config.early_stopping_patience

    for epoch in range(1, config.epochs + 1):
        train_metrics = train_one_epoch(model, train_loader, criterion, optimizer, device)
        val_metrics = evaluate(model, val_loader, criterion, device)

        # 调度器按所选类型推进：plateau 看验证准确率，其余按 epoch
        if scheduler is not None:
            if isinstance(scheduler, torch.optim.lr_scheduler.ReduceLROnPlateau):
                scheduler.step(val_metrics["accuracy"])
            else:
                scheduler.step()

        lr = optimizer.param_groups[0]["lr"]
        row = {
            "epoch": epoch,
            "train_loss": train_metrics["loss"],
            "val_loss": val_metrics["loss"],
            "train_accuracy": train_metrics["accuracy"],
            "val_accuracy": val_metrics["accuracy"],
            "lr": lr,
        }
        history.append(row)
        print(
            f"Epoch {epoch:02d}/{config.epochs:02d} | "
            f"train loss {row['train_loss']:.4f} acc {row['train_accuracy']:.4f} | "
            f"val loss {row['val_loss']:.4f} acc {row['val_accuracy']:.4f} | "
            f"lr {lr:.2e}"
        )

        # 用验证集准确率挑选模型，测试集不参与
        if val_metrics["accuracy"] > best_val_accuracy:
            best_val_accuracy = val_metrics["accuracy"]
            best_epoch = epoch
            best_state = copy.deepcopy(
                {k: v.detach().cpu() for k, v in model.state_dict().items()}
            )
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1
            if patience is not None and patience > 0 and epochs_without_improvement >= patience:
                print(
                    f"验证准确率连续 {patience} 轮未提升，早停于第 {epoch} 轮；"
                    f"最佳轮次为第 {best_epoch} 轮。"
                )
                break

    if best_state is not None:
        model.load_state_dict(best_state)

    training_seconds = time.perf_counter() - start_time
    print(
        f"最佳验证准确率 {best_val_accuracy:.4f}（第 {best_epoch} 轮），"
        f"参数量 {count_parameters(model):,}，训练耗时 {training_seconds:.2f} s"
    )
    return {
        "model": model,
        "history": history,
        "val_accuracy": float(best_val_accuracy),
        "best_epoch": best_epoch,
        "training_seconds": float(training_seconds),
        "parameters": count_parameters(model),
    }


def refit_model(model, train_loader, criterion, optimizer, scheduler, config, device, epochs=None):
    """Refit 阶段：固定超参数，在 train+val 上重训固定轮数，不再用验证集挑模型。
    history 每轮保存 epoch、train_loss、train_accuracy、lr。
    返回含 model、history、epochs、train_accuracy、train_loss、training_seconds、parameters 的字典。
    """
    total_epochs = config.epochs if epochs is None else epochs
    if total_epochs is None or total_epochs <= 0:
        raise ValueError(f"Refit 轮数必须为正整数，当前为 {total_epochs!r}")

    start_time = time.perf_counter()
    history = []
    for epoch in range(1, total_epochs + 1):
        train_metrics = train_one_epoch(model, train_loader, criterion, optimizer, device)
        if scheduler is not None:
            if isinstance(scheduler, torch.optim.lr_scheduler.ReduceLROnPlateau):
                scheduler.step(train_metrics["accuracy"])
            else:
                scheduler.step()
        lr = optimizer.param_groups[0]["lr"]
        row = {
            "epoch": epoch,
            "train_loss": train_metrics["loss"],
            "train_accuracy": train_metrics["accuracy"],
            "lr": lr,
        }
        history.append(row)
        print(
            f"Refit Epoch {epoch:02d}/{total_epochs:02d} | "
            f"train loss {row['train_loss']:.4f} acc {row['train_accuracy']:.4f} | "
            f"lr {lr:.2e}"
        )

    training_seconds = time.perf_counter() - start_time
    last = history[-1]
    print(
        f"Refit 完成 {total_epochs} 轮，训练集准确率 {last['train_accuracy']:.4f}，"
        f"参数量 {count_parameters(model):,}，训练耗时 {training_seconds:.2f} s"
    )
    return {
        "model": model,
        "history": history,
        "epochs": int(total_epochs),
        "train_accuracy": float(last["train_accuracy"]),
        "train_loss": float(last["train_loss"]),
        "training_seconds": float(training_seconds),
        "parameters": count_parameters(model),
    }
