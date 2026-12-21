"""P3-0 冒烟与回归自检：在 plant_disease_cnn 目录下运行
    python -m unittest discover -s checks -v
覆盖数据管线、三种网络、指标计算、绘图和一次完整训练（1 轮）。
"""
import os
import sys
import tempfile
import unittest

import torch

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from config import Config  # noqa: E402
from data import build_dataloaders  # noqa: E402
from main import run_experiment  # noqa: E402
from models import build_model  # noqa: E402
from models.improved_cnn import ImprovedCNN  # noqa: E402
from models.optimized_cnn import OptimizedCNN  # noqa: E402
from models.simple_cnn import SimpleCNN  # noqa: E402
from test import compute_metrics  # noqa: E402
from train import count_parameters  # noqa: E402
from transforms import build_custom_transforms  # noqa: E402

DATA_DIR = os.path.join(PROJECT_ROOT, "datasets", "beans")


class TestDataPipeline(unittest.TestCase):
    def test_classes_counts_and_batch_shape(self):
        config = Config(data_dir=DATA_DIR, epochs=1, learning_rate=1e-3, seed=42)
        loaders = build_dataloaders(config)

        self.assertEqual(loaders["classes"], ["angular_leaf_spot", "bean_rust", "healthy"])
        self.assertEqual(len(loaders["train_dataset"]), 1034)
        self.assertEqual(len(loaders["val_dataset"]), 133)
        self.assertEqual(len(loaders["test_dataset"]), 128)
        # 注: train/healthy 下有一个非图片后缀文件 healthy_train.120tore，ImageFolder 会跳过
        self.assertEqual(loaders["train_class_counts"], [345, 348, 341])

        images, labels = next(iter(loaders["train_loader"]))
        self.assertEqual(tuple(images.shape), (32, 3, 128, 128))
        self.assertEqual(tuple(labels.shape), (32,))

    def test_custom_transforms_shape(self):
        from PIL import Image

        for strategy in ("light", "leaf", "strong"):
            tf = build_custom_transforms(Config(augmentation_strategy=strategy))
            # 直接用 PIL 图像更接近真实数据管线
            img = Image.fromarray(
                (torch.rand(500, 500, 3) * 255).byte().numpy(), mode="RGB"
            )
            tensor = tf(img)
            self.assertEqual(tuple(tensor.shape), (3, 128, 128), strategy)


class TestModels(unittest.TestCase):
    def test_forward_shapes(self):
        x = torch.randn(2, 3, 128, 128)
        for model in (SimpleCNN(), ImprovedCNN(), OptimizedCNN()):
            model.eval()
            with torch.no_grad():
                y = model(x)
            self.assertEqual(tuple(y.shape), (2, 3), type(model).__name__)

    def test_parameter_counts(self):
        simple = count_parameters(SimpleCNN())
        improved = count_parameters(ImprovedCNN())
        optimized = count_parameters(OptimizedCNN())
        self.assertGreater(simple, 2_000_000)
        self.assertLess(optimized, 100_000)
        self.assertLess(optimized, simple // 20)
        print(f"参数量: simple={simple:,}, improved={improved:,}, optimized={optimized:,}")

    def test_build_model_switches(self):
        model = build_model(Config(model_name="improved", use_batchnorm=False, dropout=0.0))
        names = [type(m).__name__ for m in model.modules()]
        self.assertNotIn("BatchNorm2d", names)
        self.assertNotIn("Dropout", names)


class TestMetrics(unittest.TestCase):
    def test_compute_metrics(self):
        y_true = [0, 0, 1, 1, 2, 2]
        y_pred = [0, 1, 1, 1, 2, 0]
        metrics = compute_metrics(y_true, y_pred, ["a", "b", "c"])
        self.assertAlmostEqual(metrics["accuracy"], 4 / 6)
        self.assertEqual(len(metrics["confusion_matrix"]), 3)
        self.assertEqual(sum(map(sum, metrics["confusion_matrix"])), 6)
        for key in ("precision", "recall", "macro_f1"):
            self.assertGreaterEqual(metrics[key], 0.0)
            self.assertLessEqual(metrics[key], 1.0)
        self.assertEqual(metrics["per_class"]["a"]["support"], 2)


class TestEndToEnd(unittest.TestCase):
    def test_one_epoch_run_experiment(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Config(
                data_dir=DATA_DIR,
                output_dir=tmp,
                epochs=1,
                learning_rate=1e-3,
                seed=42,
                model_name="simple",
                augmentation=False,
            )
            record = run_experiment(config)

            for name in (
                "history.csv", "predictions.csv", "history.png",
                "confusion_matrix.png", "correct_examples.png",
                "wrong_examples.png", "metrics.json", "model.pt",
            ):
                path = os.path.join(tmp, name)
                self.assertTrue(os.path.isfile(path), name)
                self.assertGreater(os.path.getsize(path), 0, name)

            self.assertEqual(len(record["history"]), 1)
            self.assertGreater(record["parameters"], 2_000_000)
            self.assertEqual(sum(map(sum, record["confusion_matrix"])), 128)
            self.assertGreaterEqual(record["test_accuracy"], 0.0)
            self.assertLessEqual(record["test_accuracy"], 1.0)


if __name__ == "__main__":
    unittest.main()
