"""实验设置。先填写训练轮次和学习率，扩展参数可保持默认值。"""
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Config:
    data_dir: str = "datasets/beans"
    output_dir: str = "outputs"
    image_size: int = 128
    batch_size: int = 32
    num_classes: int = 3
    model_name: str = "simple"  # simple / improved / optimized
    augmentation: bool = False
    epochs: int = 8  # 任务书要求 5 至 10 轮，基线取 8 轮
    learning_rate: float = 1e-3  # Adam 常用起点
    optimizer_name: str = "Adam"
    seed: int = 42
    device: Optional[str] = None  # None 表示自动选择

    # 以下设置按所选方案使用，None 表示沿用参考行为或关闭该功能。
    augmentation_strategy: Optional[str] = None
    use_batchnorm: Optional[bool] = None
    dropout: Optional[float] = None
    scheduler_name: Optional[str] = None
    early_stopping_patience: Optional[int] = None
    weight_decay: float = 0.0
    use_class_weights: bool = False
    class_weight_values: Optional[List[float]] = None  # 显式指定类别权重（按 classes 字母序）
    sampler_strategy: Optional[str] = None

    # Refit/Test 流程：refit_from 指向已选模运行的输出目录（含 metrics.json），
    # 普通训练/验证/测试流程保持 None 即可。
    refit_from: Optional[str] = None
    refit_epochs: Optional[int] = None  # None 表示沿用源运行的最佳轮次 best_epoch
