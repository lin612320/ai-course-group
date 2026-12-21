"""模型对比表可手工整理。下面提供可选的代码整理方式。"""
from dataclasses import replace


def summarize_results(records):
    """每条记录包含模型与设置、val_accuracy、test_accuracy、parameters、
    training_seconds。可附加 Macro-F1 和混淆矩阵等，返回模型对比表。"""
    rows = []
    for record in records:
        row = {
            "setting": record.get("setting", ""),
            "model": record.get("model", ""),
            "val_accuracy": record.get("val_accuracy"),
            "test_accuracy": record.get("test_accuracy"),
            "macro_f1": record.get("macro_f1"),
            "parameters": record.get("parameters"),
            "training_seconds": record.get("training_seconds"),
        }
        rows.append(row)
    return rows


def custom_experiments(config):
    """Task 2 自主优化或 Task 3 对比与消融（选做加分）。
    自行选择改变的因素和对照条件，返回各组独立配置。
    """
    base = replace(config)
    groups = [
        ("baseline", replace(base, model_name="simple", augmentation=False,
                             output_dir="outputs/baseline")),
        ("simple_aug", replace(base, model_name="simple", augmentation=True,
                               output_dir="outputs/simple_aug")),
        ("improved", replace(base, model_name="improved", augmentation=False,
                             output_dir="outputs/improved")),
        ("improved_aug", replace(base, model_name="improved", augmentation=True,
                                 output_dir="outputs/improved_aug")),
        ("improved_dropout_only", replace(base, model_name="improved", augmentation=False,
                                          use_batchnorm=False, dropout=0.3,
                                          output_dir="outputs/improved_dropout_only")),
        ("optimized_leaf", replace(base, model_name="optimized",
                                   augmentation_strategy="leaf",
                                   output_dir="outputs/optimized_leaf")),
        ("optimized_leaf_weighted", replace(base, model_name="optimized",
                                            augmentation_strategy="leaf",
                                            use_class_weights=True,
                                            output_dir="outputs/optimized_leaf_weighted")),
    ]
    return [cfg for _, cfg in groups]
