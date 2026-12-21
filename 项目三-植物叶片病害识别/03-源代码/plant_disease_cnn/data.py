"""数据加载：reference_loaders为文档代码的函数封装；正式接口由学生完成。"""
import os

import torch
from torch.utils.data import DataLoader, WeightedRandomSampler
from torchvision import datasets

from transforms import build_transforms, train_tf


def reference_loaders():
    """【文档参考代码】仅将路径调整到本项目datasets/beans下。
    不在模块导入时执行；此示例不承担最终配置化和数据检查。
    """
    train_dataset = datasets.ImageFolder('datasets/beans/train', transform=train_tf)
    val_dataset = datasets.ImageFolder('datasets/beans/val', transform=train_tf)
    test_dataset = datasets.ImageFolder('datasets/beans/test', transform=train_tf)
    train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=32, shuffle=False)
    test_loader = DataLoader(test_dataset, batch_size=32, shuffle=False)
    print(train_dataset.classes)
    return train_loader, val_loader, test_loader


def build_dataloaders(config):
    """使用 build_transforms 和 ImageFolder，检查类别编号、样本数及首批形状。
    返回含 train_loader、val_loader、test_loader、classes、class_to_idx、
    train_class_counts 的字典。仅打乱训练集。若自定义 sampler，关闭 shuffle。
    类别频数按训练集的类别编号排列。
    """
    train_transform, eval_transform = build_transforms(config)
    root = config.data_dir
    split_dirs = {
        "train": os.path.join(root, "train"),
        "val": os.path.join(root, "val"),
        "test": os.path.join(root, "test"),
    }
    for name, path in split_dirs.items():
        if not os.path.isdir(path):
            raise FileNotFoundError(
                f"找不到 {name} 划分目录: {path}。请按 datasets/README 准备数据，"
                "目录结构应为 datasets/beans/{train,val,test}/<类别名>/<图片>。"
            )

    train_dataset = datasets.ImageFolder(split_dirs["train"], transform=train_transform)
    val_dataset = datasets.ImageFolder(split_dirs["val"], transform=eval_transform)
    test_dataset = datasets.ImageFolder(split_dirs["test"], transform=eval_transform)

    classes = train_dataset.classes
    class_to_idx = train_dataset.class_to_idx
    for name, ds in (("val", val_dataset), ("test", test_dataset)):
        if ds.class_to_idx != class_to_idx:
            raise ValueError(
                f"{name} 划分的类别编号与训练集不一致: {ds.class_to_idx} vs {class_to_idx}"
            )

    # 训练集每个类别编号对应的样本数
    train_class_counts = [0] * len(classes)
    for _, label in train_dataset.samples:
        train_class_counts[label] += 1

    sampler = build_custom_sampler(train_dataset, config)
    train_loader = DataLoader(
        train_dataset,
        batch_size=config.batch_size,
        shuffle=sampler is None,
        sampler=sampler,
        num_workers=0,
    )
    val_loader = DataLoader(
        val_dataset, batch_size=config.batch_size, shuffle=False, num_workers=0
    )
    test_loader = DataLoader(
        test_dataset, batch_size=config.batch_size, shuffle=False, num_workers=0
    )

    # 数据检查：类别名称、样本数、一个批次的张量形状
    images, labels = next(iter(train_loader))
    print(f"类别名称: {classes}")
    print(f"类别编号: {class_to_idx}")
    print(
        "样本数: "
        f"train={len(train_dataset)}, val={len(val_dataset)}, test={len(test_dataset)}"
    )
    print(f"训练集各类样本数: {train_class_counts}")
    print(f"首批图像张量形状: {tuple(images.shape)}，标签形状: {tuple(labels.shape)}")

    return {
        "train_loader": train_loader,
        "val_loader": val_loader,
        "test_loader": test_loader,
        "classes": classes,
        "class_to_idx": class_to_idx,
        "train_class_counts": train_class_counts,
        "train_dataset": train_dataset,
        "val_dataset": val_dataset,
        "test_dataset": test_dataset,
    }


def build_custom_sampler(train_dataset, config):
    """Task 3 采样方向。仅按所选方案实现，返回训练集采样器。"""
    strategy = config.sampler_strategy
    if strategy is None:
        return None
    if strategy not in ("weighted", "oversample"):
        raise ValueError(f"未知的采样策略: {strategy!r}")

    labels = [label for _, label in train_dataset.samples]
    counts = [0] * len(train_dataset.classes)
    for label in labels:
        counts[label] += 1
    # 类别越少权重越大：weight_i = 1 / count_i，再按类别总权重归一
    class_weights = [1.0 / c if c > 0 else 0.0 for c in counts]
    sample_weights = torch.tensor([class_weights[y] for y in labels], dtype=torch.double)
    return WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(train_dataset),
        replacement=True,
    )
