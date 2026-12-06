# -*- coding: utf-8 -*-
"""按任务书要求组织并打包项目二提交件。

任务书要求提交：源代码、依赖列表、运行说明、PDF 报告。
另外把报告里以文字引用的关键配图一并收进包内，方便评阅时对照；
实验产物（results/）、虚拟环境（.venv/）、缓存不打包，由运行说明中的命令重新生成。

用法（在 项目二-SVM图像分类 目录下）：
    python 05-工具脚本/build_submit.py
"""
import os
import shutil
import sys
import zipfile

STAGE = "_submit"
NAME = "项目二-SVM图像分类-提交件"
OUT = os.path.join("07-提交件", "G07-P02.zip")

SRC = os.path.join("03-源代码", "svm_project")

FILES = [
    ("提交清单.md", "提交清单.md"),
    ("01-研究报告/G07-P02-研究报告.md", "01-研究报告/G07-P02-研究报告.md"),
    ("07-提交件/G07-P02-report.pdf", "01-研究报告/G07-P02-report.pdf"),
    ("03-源代码/运行说明.md", "03-源代码/运行说明.md"),
    ("04-文档/G07-P02-分工方案.md", "04-文档/G07-P02-分工方案.md"),
    ("03-源代码/svm_project/requirements.txt", "03-源代码/requirements.txt"),
]

# 报告里的图都是文字引用，把原图收进包内
FIGURES = [
    ("图1-1_手写数字样例.png", f"{SRC}/results/task1/samples.png"),
    ("图2-1_手写数字混淆矩阵.png", f"{SRC}/results/task1/D0_validation/confusion_matrix.png"),
    ("图2-2_手写数字五张错例.png", f"{SRC}/results/task1/D0_validation/errors.png"),
    ("图2-3_T恤与衬衫双向错分.png", f"{SRC}/results/task3/confusion_pair_0_6.png"),
    ("图2-4_套头衫与衬衫双向错分.png", f"{SRC}/results/task3/confusion_pair_2_6.png"),
    ("表2-10_服装八张错例.png", f"{SRC}/results/task3/selected_test/errors.png"),
    ("图2-5_最终方案混淆矩阵.png", f"{SRC}/results/task3_final/final_kernel_test/confusion_matrix.png"),
]

EXCLUDE = {".venv", "results", "__pycache__", "datasets", ".idea", ".pytest_cache"}


def main():
    missing = [rel for rel, _ in FILES if not os.path.exists(rel)]
    missing += [name for name, p in FIGURES if not os.path.exists(p)]
    if missing:
        print("!! 缺少文件：")
        for m in missing:
            print("   ", m)
        return 1

    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    base = os.path.join(STAGE, NAME)
    os.makedirs(base)

    for src, rel in FILES:
        dst = os.path.join(base, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)

    fig_dir = os.path.join(base, "01-研究报告/配图")
    os.makedirs(fig_dir, exist_ok=True)
    for name, src in FIGURES:
        shutil.copy2(src, os.path.join(fig_dir, name))

    shutil.copytree(SRC, os.path.join(base, "03-源代码/svm_project"),
                    ignore=shutil.ignore_patterns(*EXCLUDE, "*.pyc", "*.pyo"))

    n = 0
    if os.path.exists(OUT):
        os.remove(OUT)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _, files in os.walk(base):
            for f in sorted(files):
                full = os.path.join(dirpath, f)
                arc = os.path.relpath(full, STAGE).replace(os.sep, "/")
                z.write(full, arc)
                n += 1

    print(f"打包完成：{OUT}")
    print(f"条目 {n} 个，压缩后 {os.path.getsize(OUT) / 1024 / 1024:.2f} MB")

    print("\n--- 包内结构 ---")
    for dirpath, dirnames, files in os.walk(base):
        dirnames.sort()
        rel = os.path.relpath(dirpath, STAGE)
        depth = 0 if rel == NAME else rel.count(os.sep) + 1
        print("  " * depth + os.path.basename(rel))
        for f in sorted(files):
            full = os.path.join(dirpath, f)
            print("  " * (depth + 1) + "%-40s %7.1f KB" % (f, os.path.getsize(full) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
