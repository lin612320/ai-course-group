# -*- coding: utf-8 -*-
"""按老师的提交格式组织并打包项目二提交件。

课程通知要求：
    上交一个 zip 压缩包，命名 G组号-P项目号，如 G07-P02
    包内四项：
        项目代码        文件夹  G07-P02-src
        组内贡献表      excel   G07-P02-contribution
        项目报告        pdf     G07-P02-report
        分工情况说明    pdf     G07-P02-分工情况说明

包内结构与项目一（G07-P01.zip）保持一致：zip 里有一个 G07-P02 顶层目录。
未打包：results/（可由命令重新生成）、.venv/、缓存。

用法（在 项目二-SVM图像分类 目录下）：
    python 05-工具脚本/build_submit.py
"""
import os
import shutil
import sys
import zipfile

STAGE = "_submit"
NAME = "G07-P02"
OUT = os.path.join("07-提交件", "G07-P02.zip")

SRC = os.path.join("03-源代码", "svm_project")
FIG_DIR = os.path.join("01-研究报告", "配图")

# 包内三项成品（代码目录单独 copytree）
FILES = [
    ("07-提交件/G07-P02-contribution.xlsx", f"{NAME}/{NAME}-contribution.xlsx"),
    ("07-提交件/G07-P02-report.pdf", f"{NAME}/{NAME}-report.pdf"),
    ("07-提交件/G07-P02-分工情况说明.pdf", f"{NAME}/{NAME}-分工情况说明.pdf"),
]

# 顺带放在代码目录里的材料，方便对照
SRC_EXTRA = [
    ("03-源代码/运行说明.md", f"{NAME}/{NAME}-src/运行说明.md"),
    ("03-源代码/svm_project/requirements.txt", f"{NAME}/{NAME}-src/requirements.txt"),
    ("01-研究报告/G07-P02-研究报告.md", f"{NAME}/{NAME}-src/报告源文件.md"),
    ("04-文档/G07-P02-分工情况说明.md", f"{NAME}/{NAME}-src/分工情况说明_源文件.md"),
]

EXCLUDE = {".venv", "results", "__pycache__", "datasets", ".idea", ".pytest_cache"}


def main():
    missing = [rel for rel, _ in FILES + SRC_EXTRA if not os.path.exists(rel)]
    if not os.path.isdir(SRC):
        missing.append(SRC)
    if not os.path.isdir(FIG_DIR):
        missing.append(FIG_DIR)
    if missing:
        print("!! 缺少文件：")
        for m in missing:
            print("   ", m)
        return 1

    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)
    base = os.path.join(STAGE, NAME)
    os.makedirs(base)

    # 1. 项目代码
    shutil.copytree(SRC, os.path.join(base, f"{NAME}-src", "svm_project"),
                    ignore=shutil.ignore_patterns(*EXCLUDE, "*.pyc", "*.pyo"))
    shutil.copytree(FIG_DIR, os.path.join(base, f"{NAME}-src", "配图"))
    for src, rel in SRC_EXTRA:
        dst = os.path.join(STAGE, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)

    # 2-4. 贡献表、报告、分工情况说明
    for src, rel in FILES:
        shutil.copy2(src, os.path.join(STAGE, rel))

    n = 0
    if os.path.exists(OUT):
        os.remove(OUT)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _, files in os.walk(STAGE):
            for f in sorted(files):
                full = os.path.join(dirpath, f)
                arc = os.path.relpath(full, STAGE).replace(os.sep, "/")
                z.write(full, arc)
                n += 1

    print(f"打包完成：{OUT}")
    print(f"条目 {n} 个，压缩后 {os.path.getsize(OUT) / 1024 / 1024:.2f} MB")

    print("\n--- 包内结构（前 3 层）---")
    for dirpath, dirnames, files in os.walk(base):
        dirnames.sort()
        rel = os.path.relpath(dirpath, STAGE)
        depth = 0 if rel == NAME else rel.count(os.sep) + 1
        if depth > 2:
            continue
        print("  " * depth + os.path.basename(rel) + "/")
        for f in sorted(files):
            full = os.path.join(dirpath, f)
            print("  " * (depth + 1) + "%-42s %7.1f KB" % (f, os.path.getsize(full) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
