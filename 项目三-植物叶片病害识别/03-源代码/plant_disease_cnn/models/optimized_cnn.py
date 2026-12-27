"""Task 3 轻量化方向：全局平均池化替代大全连接层。

设计要点：
- 四层 3×3 卷积（16→32→64→112）提取从低级纹理到病斑形态的特征；
- 每个卷积后接 BatchNorm2d + ReLU，前三层后接 2×2 最大池化，空间尺寸 128→64→32→16；
- 用 AdaptiveAvgPool2d((1,1)) 把 112×16×16 压成 112 维，取代 SimpleCNN 的
  16,384 维展平 + 2,097,280 参数的大全连接层；
- 分类头只保留 Dropout(0.2) 和 Linear(112, 3)，共 339 个参数。

参数量 88,995，而 SimpleCNN 的 64×16×16×128 全连接层单独就有约 209 万参数。
last_channels 与 dropout 是可选项，默认值即本报告采用的轻量化结构，用于复现实验。
（在验证集上比较了 last_channels=96/112/128 与 dropout=0.1/0.2/0.3 的组合，
最终选用 last_channels=112、dropout=0.2；测试集未参与结构筛选。）
"""
import torch.nn as nn


class OptimizedCNN(nn.Module):
    def __init__(self, num_classes=3, last_channels=112, dropout=0.2):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, kernel_size=3, padding=1),
            nn.BatchNorm2d(16),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(64, last_channels, kernel_size=3, padding=1),
            nn.BatchNorm2d(last_channels),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(p=dropout),
            nn.Linear(last_channels, num_classes),
        )

    def forward(self, x):
        """输入 [N, 3, H, W]，输出 [N, num_classes] 的 logits。"""
        return self.classifier(self.features(x))
