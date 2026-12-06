# 李行 · Task 2 自主策略提交包

# 李行 - task2.md是本部分报告，这个md文件是操作手册

本包是项目二（SVM 图像分类）Task 2 中「自主策略」部分的完整材料：报告、代码、全部中间结果与数据。目标是让组长拿到本包后，无需再向我索取任何文件即可复现本部分的每一个数字。

- 负责范围：Task 2 自主策略（报告 2.3 节）
- 起点方案：2.2 节搜索得到的 selected（RBF、C=10、gamma=0.01、标准化、无 PCA、64 维）
- 最终策略：训练集平移增强（shift-aug）
- 数据：手写数字 digits（1,797 张，sklearn `load_digits()`，种子 42，划分 1077/360/360）

## 1　目录结构

```text
李行-Task2自主策略-提交/
├── README.md                     ← 本文件
├── report/
│   └── 李行-Task2自主策略.md      ← 2.3 节报告（含表、图引用、代码）
├── svm_project/                  ← 可直接运行的完整工程
│   ├── config.py / data.py / model.py / train.py / test.py
│   ├── utils.py / visualize.py / main.py   （老师框架，未改动）
│   ├── tasks/
│   │   ├── task1.py / task2.py / task3.py  （老师框架，未改动）
│   │   ├── task2_strategy.py     ← 策略实现（validate / refit / test）
│   │   └── task2_strategy_cv.py  ← 重复交叉验证选策略
│   ├── checks/test_workflow.py
│   ├── requirements.txt
│   └── results/
│       ├── cv_selection/         ← ①–④ 交叉验证
│       └── task2_strategy/       ← ⑤ 原验证集前后对比
├── dataset/
│   └── digits.csv                ← 数据来源核对用（1,797 行 × 65 列）
└── environment/
    └── environment.json          ← 运行环境与库版本记录
```

## 2　需求项与文件对照

| 编号  | 内容                  | 位置                                                                  |
| --- | ------------------- | ------------------------------------------------------------------- |
| ①   | 重复交叉验证 + 平移增强       | `svm_project/results/cv_selection/01_shift_aug/`                    |
| ②   | 重复交叉验证 + 结构特征       | `svm_project/results/cv_selection/02_structure3/`                   |
| ③   | 重复交叉验证 + 分块池化       | `svm_project/results/cv_selection/03_block16/`                      |
| ④   | 重复交叉验证 + 不做改动       | `svm_project/results/cv_selection/04_before/`                       |
| ⑤   | 平移增强 + 原验证集（不用交叉验证） | `svm_project/results/task2_strategy/`                               |
| ⑥   | 中间生成的 csv / 图片      | 上述两个目录全部文件                                                          |
| ⑦   | 数据集                 | `dataset/digits.csv`（版本核对）；运行时由 `sklearn.datasets.load_digits()` 读取 |

①–④ 每个目录内均含：`fold_scores.csv`（15 折逐折分数）、`summary.json`（均值/标准差/OOF 误差）、`predictions.csv`（逐样本预测）、`confusion_matrix.png` 与 `confusion_counts.csv`、`errors.png` 与 `errors.json`、`classification_report.txt`。

⑤ 目录内含：`validation_comparison.csv`（前后对比表）、`before_validation/`、`shift-aug_validation/`、`structure3_validation/`（各含混淆矩阵、错例图、逐样本预测、分类报告）、`error_analysis.png`（错例与类均值图像的对照分析图）、`strategy_config.json`。

## 3　环境

| 项目                        | 取值                     |
| ------------------------- | ---------------------- |
| 操作系统                      | Windows 10（10.0.26200） |
| Python                    | 3.11.18                |
| 环境                        | conda 环境 `svm_pro`     |
| scikit-learn              | 1.9.1                  |
| NumPy / pandas            | 2.4.6 / 3.1.1          |
| scikit-image / matplotlib | 0.26.0 / 3.11.2        |
| joblib / SciPy            | 1.6.0 / 1.17.1         |
| 随机种子                      | 42                     |

完整记录见 `environment/environment.json`。注意：scikit-learn 版本会直接影响 `train_test_split` 与 SVC 的数值结果，复现时请尽量对齐 1.9.1。

## 4　复现步骤

在 `svm_project/` 目录下执行：

```powershell
conda activate svm_pro
cd svm_project

# 流程自检（应为 5 项全过）
python -m unittest discover -s checks -v

# ①–④ 重复交叉验证选策略（约 1–2 分钟，写出 results/cv_selection/）
python tasks/task2_strategy_cv.py --output results/cv_selection

# ⑤ 原验证集前后对比（写出 results/task2_strategy/）
python tasks/task2_strategy.py --stage validate

# 若要把策略模型推成最终模型，再依次执行（测试集只评一次，评前不要反复试）
python tasks/task2_strategy.py --stage refit
python tasks/task2_strategy.py --stage test
```

`refit` 与 `test` 默认输出到 `results/task2_strategy/`，与 validate 同一目录，符合「三个阶段须使用同一 `--output`」的要求。

## 5　已知情况与交接说明

1. **测试集尚未评估。** 本包全部数字都来自开发数据（训练集 + 验证集），测试集一次都没有读取。最终成绩需在方案锁定后，由组内统一执行 `refit` → `test`，且只评一次。
2. **平移增强未并入老师框架的官方流水。** 官方 `train.py` 的 `refit_final_models` 只接受 `build_pipeline` 构造的模型，不支持在 `fit` 前做数据增强，因此本策略走独立脚本 `tasks/task2_strategy.py`。若要求与官方三阶段完全一致，需要组长在 `train.py` 增加增强钩子（改动公共模块需按组内约定执行）。
3. **图的 dpi 为 130。** 这是 `visualize.py` 的默认值，低于组内「≥200」的图表规范。若要达到规范，需要调整公共模块并重跑，或在排版阶段统一重绘。
4. **原始框架未改动。** `config.py`、`data.py`、`model.py`、`train.py`、`test.py`、`utils.py`、`visualize.py`、`main.py`、`tasks/task1.py`、`tasks/task2.py`、`tasks/task3.py` 与老师下发的版本逐字节一致；新增文件只有 `tasks/task2_strategy.py` 与 `tasks/task2_strategy_cv.py`。
5. **验证方法学。** 15 折交叉验证的准确率均值与标准差来自 3 个折种子 × 5 折；混淆矩阵与错例图取 seed=42 那一轮的 OOF 预测（1,437 条，每样本一次），避免同一张图在三个种子里重复计数。

## 6　数据说明

- 运行时使用 `sklearn.datasets.load_digits()`，无需外部数据文件。
- `dataset/digits.csv` 为 1,797 行 × 65 列：前 64 列为 0–16 的像素值，末列为标签，用于核对数据来源与仓库中的 `digits.gz` 是否一致。
- 本部分只涉及手写数字，不涉及 Fashion-MNIST（后者属于 Task 3，不在本包范围内）。
