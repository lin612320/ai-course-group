# -*- coding: utf-8 -*-
"""生成项目三组内贡献表 G07-P03-contribution.xlsx。

学号取自项目一/二同名成员（项目二 05-工具脚本/build_contribution.py）。
贡献比例按项目三最初分工方案（04-文档/G07-P03-分工方案.md）的工作量估算折算：
    林子航 5.0 人天 / 18.0 人天 ≈ 28%（公共骨架 P3-0、消融与最终模型、统稿与交付）
    李行   4.5 人天 / 18.0 人天  = 25%（Task 3 轻量化、训练策略、CNN 原理、图表规范与排版）
    周以撒 4.5 人天 / 18.0 人天  = 25%（背景数据、Task 1 全流程、Task 3 易混类别分析）
    张文璟 4.0 人天 / 18.0 人天 ≈ 22%（Task 2 增强与 BN/Dropout 对照、Refit/Test 与回归验证）

用法（在 项目三-植物叶片病害识别 目录下）：
    python 05-工具脚本/build_contribution.py
"""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

ROWS = [
    ("24070031012", "林子航", "28%"),
    ("24070031008", "李行", "25%"),
    ("24040021050", "周以撒", "25%"),
    ("24020007159", "张文璟", "22%"),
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
