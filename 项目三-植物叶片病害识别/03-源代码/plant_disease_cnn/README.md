# 基于 CNN 的植物叶片病害识别（plant_disease_cnn）

使用 Beans 图像区分健康叶片、角斑病（angular_leaf_spot）和豆锈病（bean_rust）。
本目录是项目三的完整可运行工程，框架接口已在 P3-0 补全，可直接复现 Task 1–3 的实验。

## 1. 环境与数据

要求 Python 3.9+，依赖见 `requirements.txt`：

```bash
python -m pip install -r requirements.txt
```

数据集按官方划分放入 `datasets/beans`，**目录名必须是 `val` 而不是 `validation`**：

```
datasets/beans/
├── train/
│   ├── angular_leaf_spot/   345 张
│   ├── bean_rust/           348 张
│   └── healthy/             341 张（另有 1 个非图片文件被 ImageFolder 跳过）
├── val/
│   ├── angular_leaf_spot/   44 张
│   ├── bean_rust/           45 张
│   └── healthy/             44 张
└── test/
    ├── angular_leaf_spot/   43 张
    ├── bean_rust/           43 张
    └── healthy/             42 张
```

- 类别顺序按文件夹字母序：`['angular_leaf_spot', 'bean_rust', 'healthy']`，对应编号 0/1/2。
- 数据集不打进仓库（`.gitignore` 已忽略 `datasets/`）。获取方式见 `../../06-资源/数据获取说明.md`。

## 2. 快速开始

在 `plant_disease_cnn` 目录下运行：

```bash
# 流程自检：数据、三种网络、指标、绘图、1 轮端到端训练，共 7 项
python -m unittest discover -s checks -v

# Task 1 基线：SimpleCNN + 交叉熵 + Adam，8 轮，seed 42
python main.py --output outputs/task1_baseline
```

默认配置写在 `config.py`：`image_size=128`、`batch_size=32`、`epochs=8`、`learning_rate=1e-3`、`optimizer=Adam`、`seed=42`，CPU/GPU 自动选择。也可以用命令行覆盖任意字段，把每组实验落到独立 `--output` 目录：

```bash
python main.py --model improved --aug --output outputs/task2_improved_aug
python main.py --model optimized --aug-strategy leaf --scheduler plateau --early-stop 3 --output outputs/task3_strategy
python main.py --help   # 查看全部参数
```

## 3. 目录与模块

| 文件 | 作用 |
|---|---|
| `config.py` | 实验配置 `Config` 数据类（默认值即 Task 1 基线） |
| `data.py` | `build_dataloaders`（ImageFolder + DataLoader + 数据检查）、`build_custom_sampler`（Task 3 加权采样） |
| `transforms.py` | 参考变换 `train_tf/train_tf_aug/val_tf`；`build_transforms`；自拟增强 `build_custom_transforms`（`light` / `leaf` / `strong`） |
| `models/simple_cnn.py` | Task 1 基线网络（约 212 万参数，其中全连接层 209 万） |
| `models/improved_cnn.py` | Task 2 改进网络（BatchNorm + Dropout + 全局平均池化，约 9.4 万参数）；支持 `use_batchnorm` / `dropout` 消融开关，默认行为与参考实现一致 |
| `models/optimized_cnn.py` | Task 3 轻量化网络（4 层卷积 + BN + 全局平均池化 + 线性层，约 8.0 万参数） |
| `train.py` | 损失（可选类别权重）、优化器/调度器、`train_one_epoch`、`evaluate`、`fit`（按验证集保存最佳轮次，支持早停） |
| `test.py` | `compute_metrics`（宏平均 P/R/F1、混淆矩阵、逐类指标）、`evaluate_test`（逐图预测记录） |
| `visualize.py` | 训练曲线、混淆矩阵（原始计数，真实为行）、正确/错误样本图 |
| `experiments.py` | `summarize_results` 汇总对比表；`custom_experiments` 预置 Task 2/3 对照组 |
| `main.py` | 入口：设备与种子、训练、测试、保存 8 件套结果；支持命令行覆盖 |
| `checks/test_workflow.py` | P3-0 冒烟与回归自检（7 项） |

## 4. 输出文件

每次运行在 `--output` 目录下生成（`outputs/` 不进仓库）：

| 文件 | 内容 |
|---|---|
| `history.csv` | 每轮 epoch、train/val loss、train/val accuracy、学习率 |
| `history.png` | 训练/验证 loss 与 accuracy 曲线 |
| `confusion_matrix.png` | 测试集混淆矩阵（计数，未归一化；真实为行、预测为列） |
| `correct_examples.png` / `wrong_examples.png` | 预测正确/错误的叶片原图，标题含真实与预测类别及置信度 |
| `predictions.csv` | 测试集逐图记录：path、true_label、pred_label、confidence |
| `metrics.json` | 测试集 Accuracy / Macro-Precision / Macro-Recall / Macro-F1、逐类指标、混淆矩阵、参数量、训练耗时、完整配置与逐轮 history |
| `model.pt` | 验证集最佳轮次的权重 |

## 5. 实验约定

- 选模型只看验证集；测试集在方案确定后评一次。
- 每组实验用独立 `--output`，不覆盖别人的结果。
- 随机种子固定为 42；CPU 与 GPU 结果可能略有差异，报告中注明运行设备。
- 公共模块（`config.py`、`data.py`、`train.py`、`test.py`、`main.py`、`models/__init__.py`、`visualize.py`、`experiments.py`）只有组长有写权限，改动前先在群里发《改动申请》。`transforms.py` 的 `build_custom_transforms` 归张文璟，`models/optimized_cnn.py` 归李行。
- 详细分工、排期与验收标准见 `../../04-文档/G07-P03-分工方案.md`。
