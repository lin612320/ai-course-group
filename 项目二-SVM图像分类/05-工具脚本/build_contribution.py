# -*- coding: utf-8 -*-
"""生成项目二组内贡献表 G07-P02-contribution.xlsx。

学号取自项目一的同名学生（项目一 07-提交件/G07-P01-contribution.xlsx）。
贡献比例按分工方案里的工作量估算（人天）折算后微调：
    林子航 4.0 人天（Task 3 全部、公共模块维护、集成统稿、报告与交付物制作）
    李行   3.0 人天（Task 2 自主策略设计与实现、交叉验证、图表规范）
    张文璟 2.0 人天（Task 2 三组对照、39 组搜索、refit/test、公共模块回归验证）
    周以撒 1.5 人天（Task 1 全流程、数据来源与划分核验、第 1 章与 2.1 节）

用法（在 项目二-SVM图像分类 目录下）：
    python 05-工具脚本/build_contribution.py
"""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

ROWS = [
    ("24070031012", "林子航", "35%"),
    ("24070031008", "李行", "26%"),
    ("24040021050", "周以撒", "20%"),
    ("24020007159", "张文璟", "19%"),
]

OUT = os.path.join("07-提交件", "G07-P02-contribution.xlsx")
THIN = Side(style="thin", color="000000")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "组内贡献表"

    ws["A1"] = "项目二 SVM 图像分类　组内贡献表"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "组号：G07　　项目号：P02"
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
    for sid, name, pct in ROWS:
        print(f"  {sid}  {name}  {pct}")


if __name__ == "__main__":
    main()
