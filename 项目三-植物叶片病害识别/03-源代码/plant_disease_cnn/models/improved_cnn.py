"""【文档参考代码】Task 2改进网络；保持参考实现，不预先完成消融开关。

P3-0 仅增加可选构造参数，默认值与原参考实现完全一致：
    ImprovedCNN() 等价于 ImprovedCNN(use_batchnorm=True, dropout=0.3)
消融实验时可关闭 BatchNorm 或 Dropout，无需另写网络。
"""
import torch.nn as nn


class ImprovedCNN(nn.Module):
    def __init__(self, num_classes=3, use_batchnorm=True, dropout=0.3):
        super().__init__()
        self.features = self._make_features(use_batchnorm)
        classifier = [nn.Flatten()]
        if dropout and dropout > 0:
            classifier.append(nn.Dropout(p=dropout))
        classifier.append(nn.Linear(128, num_classes))
        self.classifier = nn.Sequential(*classifier)

    @staticmethod
    def _make_features(use_batchnorm):
        layers = []
        for in_channels, out_channels in ((3, 32), (32, 64), (64, 128)):
            layers.append(nn.Conv2d(in_channels, out_channels, 3, padding=1))
            if use_batchnorm:
                layers.append(nn.BatchNorm2d(out_channels))
            layers.append(nn.ReLU())
            layers.append(nn.MaxPool2d(2))
        # 最后一层池化后是 128×16×16，用全局平均池化压成 128×1×1
        layers.append(nn.AdaptiveAvgPool2d((1, 1)))
        return nn.Sequential(*layers)

    def forward(self, x):
        return self.classifier(self.features(x))

# 选做消融时可自行扩展构造参数。参考模型还改变了通道数和池化方式。
