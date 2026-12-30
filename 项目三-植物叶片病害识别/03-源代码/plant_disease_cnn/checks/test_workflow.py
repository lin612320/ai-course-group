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
from data import build_dataloaders, build_refit_dataloaders  # noqa: E402
from main import parse_args, run_experiment, run_refit  # noqa: E402
from models import build_model  # noqa: E402
from models.improved_cnn import ImprovedCNN  # noqa: E402
from models.optimized_cnn import OptimizedCNN  # noqa: E402
from models.simple_cnn import SimpleCNN  # noqa: E402
from test import compute_metrics  # noqa: E402
from train import build_criterion, count_parameters  # noqa: E402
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

    def test_refit_dataloaders_merge_train_and_val(self):
        config = Config(data_dir=DATA_DIR, epochs=1, learning_rate=1e-3, seed=42)
        loaders = build_refit_dataloaders(config)

        self.assertEqual(loaders["classes"], ["angular_leaf_spot", "bean_rust", "healthy"])
        self.assertEqual(loaders["train_size"], 1034)
        self.assertEqual(loaders["val_size"], 133)
        self.assertEqual(loaders["refit_size"], 1167)
        self.assertEqual(loaders["test_size"], 128)
        self.assertEqual(loaders["refit_class_counts"], [389, 393, 385])

        images, labels = next(iter(loaders["refit_loader"]))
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

    def test_refit_test_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_dir = os.path.join(tmp, "selection")
            refit_dir = os.path.join(tmp, "refit")
            run_experiment(Config(
                data_dir=DATA_DIR,
                output_dir=source_dir,
                epochs=1,
                learning_rate=1e-3,
                seed=42,
                model_name="simple",
                augmentation=False,
            ))

            record = run_refit(Config(
                data_dir=DATA_DIR,
                output_dir=refit_dir,
                refit_from=source_dir,
                refit_epochs=1,
                device="cpu",
            ))

            for name in (
                "history.csv", "predictions.csv", "history.png",
                "confusion_matrix.png", "correct_examples.png",
                "wrong_examples.png", "metrics.json", "model.pt",
            ):
                path = os.path.join(refit_dir, name)
                self.assertTrue(os.path.isfile(path), name)
                self.assertGreater(os.path.getsize(path), 0, name)

            self.assertEqual(record["stage"], "refit")
            self.assertEqual(record["refit_epochs"], 1)
            self.assertEqual(record["refit_size"], 1167)
            self.assertEqual(record["refit_class_counts"], [389, 393, 385])
            self.assertEqual(record["test_size"], 128)
            self.assertEqual(len(record["history"]), 1)
            self.assertNotIn("val_loss", record["history"][0])
            self.assertEqual(record["selection"]["output_dir"], os.path.normpath(source_dir))
            self.assertEqual(sum(map(sum, record["confusion_matrix"])), 128)
            self.assertGreaterEqual(record["test_accuracy"], 0.0)
            self.assertLessEqual(record["test_accuracy"], 1.0)

            with self.assertRaises(ValueError):
                run_refit(Config(
                    data_dir=DATA_DIR,
                    output_dir=source_dir,
                    refit_from=source_dir,
                    refit_epochs=1,
                ))

    def test_refit_cli_defaults(self):
        config = parse_args(["--refit-from", "outputs/demo", "--refit-epochs", "3"])
        self.assertEqual(config.refit_from, "outputs/demo")
        self.assertEqual(config.refit_epochs, 3)
        self.assertEqual(config.output_dir, "outputs")

    def test_custom_class_weight_values(self):
        config = parse_args(["--class-weight-values", "1.0,1.3,1.0"])
        self.assertEqual(config.class_weight_values, [1.0, 1.3, 1.0])
        criterion = build_criterion(config, [345, 348, 341], torch.device("cpu"))
        self.assertIsNotNone(criterion.weight)
        self.assertAlmostEqual(float(criterion.weight.mean()), 1.0, places=5)
        self.assertGreater(float(criterion.weight[1]), float(criterion.weight[0]))
        with self.assertRaises(ValueError):
            build_criterion(Config(class_weight_values=[1.0, 1.3]), [345, 348, 341], torch.device("cpu"))
        with self.assertRaises(ValueError):
            build_criterion(Config(class_weight_values=[1.0, 0.0, 1.0]), [345, 348, 341], torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
