"""Open each workbook in Excel (COM), recalculate fully, save — so cached values exist for readxl.

Usage: uv run --with pywin32 python finalize_excel.py [names...]
"""
import sys
from pathlib import Path

import win32com.client as win32

OUT = Path(__file__).resolve().parent.parent
names = sys.argv[1:] or ["case-m2", "case-m3", "case-key", "template"]

xl = win32.DispatchEx("Excel.Application")
xl.Visible = False
xl.DisplayAlerts = False
try:
    for n in names:
        p = str(OUT / f"{n}.xlsx")
        wb = xl.Workbooks.Open(p)
        xl.CalculateFull()
        wb.Worksheets("Інструкція").Activate()
        wb.Save()
        wb.Close(SaveChanges=False)
        print("finalized", p)
finally:
    xl.Quit()
