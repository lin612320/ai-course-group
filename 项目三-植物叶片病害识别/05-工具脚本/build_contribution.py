# -*- coding: utf-8 -*-
"""生成项目三组内贡献表 G07-P03-contribution.xlsx。

学号取自项目一/二同名成员（项目二 05-工具脚本/build_contribution.py）。
贡献比例按项目三实际交付与仓库提交核定（可在提交课程平台前按组内确认微调后重跑）：
    林子航 40%（公共骨架、Refit 流水、Task 2 补齐、Task 3 易混/消融/最终模型、回归与统稿打包）
    李行   28%（轻量化网络 OptimizedCNN、11 组训练策略对照、CNN 原理与 2.3.1–2.3.2 节）
    周以撒 20%（背景数据核验、SimpleCNN 形状推导、Task 1 基线全流程与 1.1–1.2 / 2.1 节）
    张文璟 12%（前期分工与分支协调；原分配 Task 2 与回归验证由组长补齐）

用法（在 项目三-植物叶片病害识别 目录下）：
    python 05-工具脚本/build_contribution.py
"""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

ROWS = [
    ("24070031012", "林子航", "40%"),
    ("24070031008", "李行", "28%"),
    ("24040021050", "周以撒", "20%"),
    ("24020007159", "张文璟", "12%"),
]

OUT = os.path.join("07-提交件", "G07-P03-contribution.xlsx")
THIN = Side(style="thin", color="000000")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "组内贡献表"

    ws["A1"] = "项目三 基于 CNN 的植物叶片病害识别　组内贡献表"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "组号：G07　　项目号：P03"
    ws.merge_cells("A1:C1")
    ws.merge_cells("A2:C2")
    for cell in (ws["A1"], ws["A2"]):
        cell.alignment = Alignment(horizontal="center", vertical="center")

    header = ["学号", "姓名", "贡献百分比"]
    for col, value in enumerate(header, 1):
        c = ws.cell(row=3, column=col, value=value)
        c.font = Font(bold=True)
        c.alignment = Alignment(horizontal="center")
        c.border = BORDER

    for r, (sid, name, pct) in enumerate(ROWS, start=4):
        for col, value in enumerate((sid, name, pct), 1):
            c = ws.cell(row=r, column=col, value=value)
            c.alignment = Alignment(horizontal="center")
            c.border = BORDER

    last = 3 + len(ROWS) + 1
    ws.cell(row=last, column=1, value="合计").font = Font(bold=True)
    ws.cell(row=last, column=3, value="100%").font = Font(bold=True)
    for col in range(1, 4):
        ws.cell(row=last, column=col).alignment = Alignment(horizontal="center")
        ws.cell(row=last, column=col).border = BORDER

    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 14

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    wb.save(OUT)
    print("已生成", OUT)


if __name__ == "__main__":
    main()
