"""Task 1和Task 2的预处理。仅整理变量名供模块调用。"""
from torchvision import transforms

# ImageNet 统计量，与参考代码保持一致
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

train_tf = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

train_tf_aug = transforms.Compose([
    transforms.Resize((144, 144)),
    transforms.RandomResizedCrop(128, scale=(0.8, 1.0)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

val_tf = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

# Task 2 / Task 3 自拟增强策略：只改训练变换，验证和测试始终用 val_tf。
# light  : 轻量增强，翻转 + 小角度旋转，不裁剪，保留病斑位置
# leaf   : 面向叶片的增强，旋转 + 平移 + 翻转 + 温和颜色扰动，不做大幅裁剪
# strong : 强增强，随机裁剪 + 旋转 + 颜色扰动 + 随机擦除
CUSTOM_AUGMENTATIONS = ("light", "leaf", "strong")


def build_custom_transforms(config):
    """Task 2 自主优化或 Task 3 增强方向。自行设计组合及强度，返回训练变换。"""
    strategy = config.augmentation_strategy
    size = config.image_size

    if strategy == "light":
        return transforms.Compose([
            transforms.Resize((size, size)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=10),
            transforms.ToTensor(),
            transforms.Normalize(mean=MEAN, std=STD)
        ])

    if strategy == "leaf":
        # 不做 RandomResizedCrop：裁剪可能切掉叶片边缘的病斑
        return transforms.Compose([
            transforms.Resize((size, size)),
            transforms.RandomAffine(degrees=15, translate=(0.05, 0.05)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomVerticalFlip(p=0.5),
            transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1),
            transforms.ToTensor(),
            transforms.Normalize(mean=MEAN, std=STD),
            transforms.RandomErasing(p=0.1, scale=(0.02, 0.05), value=0)
        ])

    if strategy == "strong":
        side = int(round(size * 1.125))
        return transforms.Compose([
            transforms.Resize((side, side)),
            transforms.RandomResizedCrop(size, scale=(0.8, 1.0)),
            transforms.RandomRotation(degrees=15),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
            transforms.ToTensor(),
            transforms.Normalize(mean=MEAN, std=STD),
            transforms.RandomErasing(p=0.2, scale=(0.02, 0.08), value=0)
        ])

    raise ValueError(
        f"未知的增强策略: {strategy!r}，可选 {CUSTOM_AUGMENTATIONS} 或 None"
    )


def build_transforms(config):
    """根据 augmentation 选择训练变换，返回 (train_transform, eval_transform)。
    验证和测试共用确定性变换。使用自拟策略时再调用 build_custom_transforms。"""
    if config.augmentation_strategy is not None:
        return build_custom_transforms(config), val_tf
    if config.augmentation:
        return train_tf_aug, val_tf
    return train_tf, val_tf
