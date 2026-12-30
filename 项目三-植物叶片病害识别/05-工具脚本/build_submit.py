# -*- coding: utf-8 -*-
"""按课程提交格式组织并打包项目三提交件 G07-P03.zip。

沿用项目一（G07-P01.zip）与项目二（G07-P02.zip）四项结构：
    G07-P03/
    ├── G07-P03-src/                # 源代码、运行说明、依赖、报告与分工源文件、原始配图、汇总脚本
    ├── G07-P03-contribution.xlsx   # 组内贡献表
    ├── G07-P03-report.pdf          # 项目研究报告（内联全部 12 张配图）
    └── G07-P03-分工情况说明.pdf      # 分工情况说明

未打包：datasets/（Beans 约 133 MB，按数据获取说明下载）、outputs/（27 组结果可由命令复现）、.venv/、缓存。

用法（在 项目三-植物叶片病害识别 目录下）：
    python 05-工具脚本/build_submit.py
"""
import os
import re
import shutil
import sys
import zipfile

STAGE = "_submit"
NAME = "G07-P03"
OUT = os.path.join("07-提交件", "G07-P03.zip")

SRC = os.path.join("03-源代码", "plant_disease_cnn")
FIG_DIR = os.path.join("01-研究报告", "配图")

FILES = [
    ("07-提交件/G07-P03-contribution.xlsx", f"{NAME}/{NAME}-contribution.xlsx"),
    ("07-提交件/G07-P03-report.pdf", f"{NAME}/{NAME}-report.pdf"),
    ("07-提交件/G07-P03-分工情况说明.pdf", f"{NAME}/{NAME}-分工情况说明.pdf"),
]

SRC_EXTRA = [
    ("03-源代码/运行说明.md", f"{NAME}/{NAME}-src/运行说明.md"),
    ("03-源代码/plant_disease_cnn/requirements.txt", f"{NAME}/{NAME}-src/requirements.txt"),
    ("01-研究报告/G07-P03-研究报告.md", f"{NAME}/{NAME}-src/报告源文件.md"),
    ("04-文档/G07-P03-分工情况说明.md", f"{NAME}/{NAME}-src/分工情况说明_源文件.md"),
    ("06-资源/数据获取说明.md", f"{NAME}/{NAME}-src/数据获取说明.md"),
    ("05-工具脚本/build_ablation_and_plots.py", f"{NAME}/{NAME}-src/build_ablation_and_plots.py"),
    ("提交清单.md", f"{NAME}/{NAME}-src/提交清单.md"),
]

EXCLUDE = {".venv", "outputs", "datasets", "__pycache__", ".idea", ".pytest_cache"}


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

    # 1. 项目代码与辅助源文件
    shutil.copytree(
        SRC,
        os.path.join(base, f"{NAME}-src", "plant_disease_cnn"),
        ignore=shutil.ignore_patterns(*EXCLUDE, "*.pyc", "*.pyo", "*.pt", "*.pth"),
    )
    # 仅拷贝报告源文件实际引用的配图，与项目二保持一致
    report_text = open("01-研究报告/G07-P03-研究报告.md", encoding="utf-8").read()
    used_figs = sorted(set(re.findall(r"\(配图/([^)]+)\)", report_text)))
    dst_fig_dir = os.path.join(base, f"{NAME}-src", "配图")
    os.makedirs(dst_fig_dir, exist_ok=True)
    for fname in used_figs:
        shutil.copy2(os.path.join(FIG_DIR, fname), os.path.join(dst_fig_dir, fname))
    for src, rel in SRC_EXTRA:
        dst = os.path.join(STAGE, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)

    # 2-4. 贡献表、报告 PDF、分工情况说明 PDF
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
            print("  " * (depth + 1) + "%-44s %7.1f KB" % (f, os.path.getsize(full) / 1024))

    shutil.rmtree(STAGE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
