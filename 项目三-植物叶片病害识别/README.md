# 项目三 · 基于 CNN 的植物叶片病害识别

使用 PyTorch 构建卷积神经网络，对 Beans 数据集中的豆类叶片图像区分 **健康（healthy）**、**角斑病（angular_leaf_spot）** 和 **豆锈病（bean_rust）** 三种状态。先训练基础模型，再结合训练曲线和错分样本分析泛化能力，最后自选方向做优化与消融。

## 当前状态

| 阶段 | 内容 | 状态 |
|---|---|---|
| 阶段 0 | 公共骨架 P3-0：补全框架全部接口、修正数据布局、命令行覆盖、7 项自检、SimpleCNN 基线跑通 | 已完成 |
| 阶段 1 | Task 1 基线 / Task 2 增强与 BN-Dropout / Task 3 轻量化 | 待认领（issue P3-2 ~ P3-6） |
| 阶段 2 | 训练策略、易混类别、消融与最终模型、refit/test | 待认领（issue P3-7 ~ P3-10） |
| 阶段 3 | 图表规范与排版、交叉复核、统稿与提交包 | 待认领（issue P3-11 ~ P3-13） |

## 目录

```
项目三-植物叶片病害识别/
├── 01-研究报告/              # 报告正文（Markdown 源稿 + 配图）
├── 02-演示/                  # 汇报用 pptx / pdf
├── 03-源代码/
│   └── plant_disease_cnn/    # 完整可运行工程（见其 README.md）
├── 04-文档/
│   ├── G07-P03-分工方案.md    # 分工、排期、验收标准
│   └── 回归测试记录.md        # 阶段 0 自检与回归验证记录
├── 05-工具脚本/              # 报告/PPT 生成脚本
├── 06-资源/
│   └── 数据获取说明.md        # Beans 数据集来源与目录结构
└── 07-提交件/                # 报告 PDF、贡献表、G07-P03 提交包
```

## 快速开始

```powershell
cd 03-源代码/plant_disease_cnn
python -m pip install -r requirements.txt
python -m unittest discover -s checks -v
python main.py --output outputs/task1_baseline
```

数据集需按 `06-资源/数据获取说明.md` 放到 `03-源代码/plant_disease_cnn/datasets/beans/`，不进仓库。运行参数、输出文件说明见 `03-源代码/plant_disease_cnn/README.md`。

## 任务书要点

- **Task 1**：Dataset/DataLoader 数据检查；SimpleCNN 各层通道与尺寸变化；交叉熵 + Adam 训练 5–10 轮；训练/验证曲线；测试集 Accuracy、Precision、Recall、Macro-F1、混淆矩阵；正确/错误样本展示与错分原因。
- **Task 2**：以 SimpleCNN 为基线，比较数据增强前后验证/测试表现；引入 BatchNorm 与 Dropout，分析训练稳定性与泛化差距；至少两种改进组合；讨论易混类别。
- **Task 3**：自定优化目标，从增强策略、轻量化、训练策略、易混类别四个方向中自选并说明理由；与 Task 1/2 模型对比；做消融实验；分析最终混淆矩阵与仍错分图像。

完整任务书见工作区 `项目三植物叶片病害识别/CNN植物叶片病害识别_项目任务书 .pdf`。

## 分工与 issue

14 个任务已拆成 GitHub issue（`P03` 标签，P3-0 ~ P3-13），认领方式与排期见 `04-文档/G07-P03-分工方案.md`。公共模块只有组长有写权限，其余人提《改动申请》。
