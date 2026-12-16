"""Build the course workbook (case versions + blank template) for the IIB risk-management course.

Usage (from this folder):
    uv run --with openpyxl --with numpy python build_workbook.py

Outputs (one level up, in materials/):
    template.xlsx   — blank "risk passport" for a team's own company
    case-m2.xlsx    — case "Ясенка" after chapter 2 (register key + data for quantification)
    case-m3.xlsx    — case after chapter 3 (new FX rate, treatment options; package flags off)
    case-key.xlsx   — instructor key (package chosen, KRIs filled)

All four share one engine; only the inputs differ. openpyxl writes formulas without cached
values: run finalize_excel.py afterwards (Excel via COM) to recalculate and save them, so that
readxl / previews see numbers.
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as COL
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.formula import ArrayFormula

HERE = Path(__file__).resolve().parent
OUT = HERE.parent

NROWS = 2000          # Monte Carlo iterations
NEV = 10              # event-risk slots in the register (table A)
NB = 10               # other-risk slots (table B)
NOPT = 5              # treatment options
SEED = 2027
MC_HEAD = 30          # header row of the simulation table
MC_FIRST = MC_HEAD + 1
MC_LAST = MC_HEAD + NROWS

# ----------------------------------------------------------------------------- styles
F_INPUT = PatternFill("solid", fgColor="FFF2CC")
F_HEAD = PatternFill("solid", fgColor="1F3864")
F_SUB = PatternFill("solid", fgColor="D9E1F2")
F_KEY = PatternFill("solid", fgColor="E2EFDA")
ZONE_FILL = {"low": "C6EFCE", "mid": "FFEB9C", "high": "F8CBAD", "crit": "FF8B8B"}
WHITE_B = Font(bold=True, color="FFFFFF")
BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14, color="1F3864")
SECTION = Font(bold=True, size=12, color="1F3864")
NOTE = Font(italic=True, size=9, color="595959")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
TOP = Alignment(vertical="top")


def solid(color: str) -> PatternFill:
    """Fill usable both as a cell style and in conditional formatting (which reads bgColor)."""
    return PatternFill(fill_type="solid", start_color=color, end_color=color)


def paint(series, color, line_only=False):
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties
    gp = series.graphicalProperties or GraphicalProperties()
    if not line_only:
        gp.solidFill = color
    gp.line = gp.line or LineProperties()
    gp.line.solidFill = color
    series.graphicalProperties = gp


def no_vary(chart, color="1F3864", line_only=False):
    """One colour for all points of a single-series chart (openpyxl defaults to varyColors)."""
    chart.varyColors = False
    for s in chart.series:
        paint(s, color, line_only)

MLN = '#,##0.00'
PCT = '0.0%'
INT = '#,##0'
RATE = '0.00'

D = "'0_Дані'!"
R = "'1_Реєстр'!"
M = "'2_Модель'!"
S = "'6_Рішення'!"
C_ = "'_calc'!"
U_ = "'_U'!"
MC = "'5_Монте-Карло'!"

# fixed input cells in 0_Дані
EBITDA, CASH, CREDIT, RATEC = "$C$7", "$C$8", "$C$9", "$C$10"
PRICE, CUR, S0, CYCLE, PAY, FIXED = "$C$13", "$C$14", "$C$15", "$C$16", "$C$17", "$C$18"
VROW = {1: 22, 2: 23, 3: 24, 4: 25}   # V1 FX multiplier, V2 volume, V3 local VC, V4 FX VC
MODE = "$C$28"


def d(ref: str) -> str:
    return D + ref


def tri(u: str, a: str, c: str, b: str) -> str:
    """Inverse CDF of the triangular distribution (min a, mode c, max b) as an Excel expression."""
    return (f"IF({b}={a},{a},IF({u}<({c}-{a})/({b}-{a}),{a}+SQRT({u}*({b}-{a})*({c}-{a})),"
            f"{b}-SQRT((1-{u})*({b}-{a})*({b}-{c}))))")


def head(ws, row, labels, col0=1, height=None):
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=col0 + i, value=lab)
        c.fill, c.font, c.alignment, c.border = F_HEAD, WHITE_B, CENTER, BOX
    if height:
        ws.row_dimensions[row].height = height


def put(ws, ref, value, fmt=None, inp=False, bold=False, wrap=False, box=True):
    c = ws[ref]
    c.value = value
    if fmt:
        c.number_format = fmt
    if inp:
        c.fill = F_INPUT
    if bold:
        c.font = BOLD
    c.alignment = WRAP if wrap else TOP
    if box:
        c.border = BOX
    return c


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = TITLE
    if sub:
        ws["A2"] = sub
        ws["A2"].font = NOTE


def widths(ws, spec: dict):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w


# ============================================================================ case data
EV_KEY = [  # id, category, cause, event, consequence, owner, P-score, I-score, p, min, mode, max, extra-liq, strategy, measure
    ("R01", "Операційний: енергетика", "Удари по енергосистемі взимку", "Відключення понад 4 год/добу протягом 3+ тижнів",
     "Недовиробництво, зірвані тижневі поставки, штрафи €5 000 за вікно", "Директор з виробництва", 4, 3, 0.50, 2, 4, 8, 0,
     "Зменшити", "Промисловий генератор на сезон"),
    ("R02", "Логістика", "Протести перевізників і черги на польському кордоні", "Вантажівки стоять на кордоні понад 5 діб",
     "Зірвані вікна поставки, штрафи, переповнений склад", "Керівник логістики", 3, 3, 0.25, 1, 2.5, 5, 0,
     "Зменшити", "Резервний пункт пропуску, буферний запас у Польщі"),
    ("R03", "Персонал", "Мобілізація та виїзд працівників за кордон", "Втрата 3+ операторів ЧПУ чи майстрів змін",
     "Падіння продуктивності, понаднормові, навчання новачків", "Директор з виробництва / HR", 3, 2, 0.30, 0.5, 1.5, 3.5, 0,
     "Зменшити", "Бронювання, крос-навчання, бонуси утримання"),
    ("R04", "Якість", "Волога деревина, пошкодження упаковки в дорозі", "Hemvist бракує партію",
     "Повернення, повторне виробництво, штраф", "Керівник служби якості", 3, 2, 0.30, 0.4, 1.2, 3, 0,
     "Прийняти", "Контроль у межах поточних процедур"),
    ("R05", "Воєнний", "Ракетні та дронові удари", "Пошкодження цеху або складу готової продукції",
     "Зупинка на тижні чи місяці, знищені запаси", "Власник", 1, 5, 0.02, 15, 30, 60, 0,
     "Передати", "Страхування воєнних ризиків майна"),
    ("R06", "Кредитний / ліквідність", "Касові проблеми в Hemvist або спір щодо якості", "Оплата затримується на 30+ днів",
     "Відсотки за кредитом; касовий розрив ≈ 9 млн грн", "Фінансова директорка", 2, 1, 0.12, 0.1, 0.2, 0.4, 9,
     "Передати", "Факторинг без регресу"),
    ("R07", "Постачання", "Один постачальник фурнітури (Польща)", "Зрив поставки фурнітури на 2+ тижні",
     "Простій лінії складання", "Керівник закупівель", 2, 2, 0.12, 0.3, 0.8, 2, 0,
     "Зменшити", "Другий постачальник, страховий запас"),
]
B_KEY = [  # id, category, cause, event, consequence, owner, P, I, type, how modelled, strategy, measure
    ("B01", "Валютний", "Зміцнення гривні до євро", "Середній курс за рік контракту нижчий за поточний",
     "Ціна фіксована в євро: гривнева виручка і маржа падають", "Фінансова директорка", 3, 4, "Загроза",
     "Змінна V1 (курс)", "Зменшити", "Форвард на частину валютної виручки"),
    ("B02", "Ціновий", "Подорожчання деревини, зростання зарплат", "Гривневі змінні витрати перевищують 6 500 грн/од.",
     "Маржа зменшується при фіксованій ціні", "Керівник закупівель", 3, 4, "Загроза",
     "Змінна V3 (витрати в грн)", "Зменшити", "Річний контракт на деревину"),
    ("B03", "Ринковий", "Слабкі продажі Hemvist", "Мережа замовляє менше 9 500 од. за рік",
     "Постійні витрати третьої зміни розподіляються на менший обсяг", "Комерційний директор", 2, 3, "Загроза",
     "Змінна V2 (обсяг)", "Прийняти", "Гарантований мінімум 8 400 од. у договорі"),
    ("B04", "Логістика", "Ціни на пальне і фрахт, курс", "Валютні витрати перевищують €42/од.",
     "Маржа зменшується", "Керівник логістики", 3, 3, "Загроза",
     "Змінна V4 (валютні витрати)", "Прийняти", "Тендер перевізників на рік"),
    ("B05", "Стратегічний", "Hemvist стане ≈ 28% виручки", "Мережа диктує ціну або не продовжує контракт",
     "Залежність від одного клієнта, незавантажена третя зміна", "Власник", 3, 4, "Загроза",
     "Якісно; частково в дереві рішень", "Зменшити", "Паралельний пошук 2-ї мережі в ЄС"),
    ("B06", "Ключова особа", "Власник особисто веде переговори й погоджує все", "Рішення затримуються, власник перевантажений",
     "Повільна реакція на збої, напруга з мережею", "Власник", 3, 3, "Загроза",
     "Якісно", "Зменшити", "Делегувати акаунт Hemvist комерційному директору"),
    ("B07", "Репутаційний", "Дилери в Україні отримають менше уваги й продукції", "Втрата 2–3 ключових дилерів",
     "Падіння внутрішніх продажів", "Комерційний директор", 3, 3, "Загроза",
     "Якісно", "Зменшити", "Квота потужності під внутрішній ринок"),
    ("O01", "Стратегічний", "Hemvist відкриває магазини в Чехії й Словаччині", "Розширення контракту на нові країни",
     "Додатковий обсяг і вихід у ЄС без посередників", "Власник", 3, 4, "Можливість",
     "Дерево рішень", "Використати", "Бездоганний перший рік як аргумент"),
    ("O02", "Ринковий", "Референс від мережі ЄС", "Інші мережі запрошують до тендерів",
     "Нові канали збуту", "Комерційний директор", 3, 3, "Можливість",
     "Якісно", "Використати", "Кейс для презентацій іншим мережам"),
]
OPT_KEY = [  # id, name, strategy, cost, revpct, pay, h, fwd, comm, coll, target, pm, im, description
    ("T1", "Форвард на продаж EUR", "Зменшити (хеджувати)", None, None, None, 0.70, 49.97, 0.002, 0.05, None, None, None,
     "70% очікуваної валютної виручки за курсом 49,97; гарантійний депозит 5%"),
    ("T2", "Оренда промислового генератора", "Зменшити", 1.5, None, None, None, None, None, None, "R01", 1, 0.2,
     "Генератор 400 кВт на сезон, монтаж, резерв пального; втрати від блекаутів −80%"),
    ("T3", "Факторинг без регресу", "Передати", None, 0.024, 5, None, None, None, None, "R06", 0, 1,
     "Банк викуповує рахунки Hemvist за 2,4% суми; гроші на 5-й день"),
    ("T4", "Страхування воєнних ризиків", "Передати", 0.6, None, None, None, None, None, None, "R05", 1, 0.15,
     "Премія 0,6 млн; покриває 85% збитку від пошкодження майна"),
    ("T5", "Посилений вихідний контроль якості", "Зменшити", 1.2, None, None, None, None, None, None, "R04", 0.33, 1,
     "Лабораторія вологості й додатковий контролер; брак рідше втричі"),
]
KRI_KEY = [  # KRI, risk, current, warn, act, owner, action
    ("Курс EUR/UAH (НБУ), грн", "B01", 48.99, "< 48,0", "< 47,0", "Фінансова директорка",
     "Збільшити частку форварду, переговори з Hemvist про ціну на 2-й рік"),
    ("Відключення, годин на тиждень", "R01", 0, "> 20", "> 35", "Директор з виробництва",
     "Генератор на повну потужність, переносимо зміни на нічні години"),
    ("Час проходження кордону, годин", "R02", 30, "> 48", "> 96", "Керівник логістики",
     "Інший пункт пропуску, відвантаження з буферного складу в Польщі"),
    ("Зірвані вікна поставки за квартал", "R01, R02", 0, "1", "2", "Директор з виробництва",
     "Ескалація власнику; третій зрив дає Hemvist право розірвати контракт"),
    ("Вакансії операторів ЧПУ", "R03", 1, "2", "4", "HR",
     "Перенавчання з інших дільниць, бонуси утримання"),
]

COMMON = dict(
    company="ТОВ «Ясенка» — експортний контракт з мережею Hemvist",
    ebitda=35, cash=12, credit=20, rate=0.16,
    price=200, cur="EUR", cycle=28, pay=60, fixed=4.5,
    V=[(0.93, 1.02, 1.09), (8400, 11000, 12000), (5850, 6100, 6900), (33, 37, 48)],
    V_note=["Казначейство банку-партнера: середній курс за рік контракту відносно поточного",
            "Прогноз продажів Hemvist; 8 400 — гарантований мінімум у договорі",
            "Закупівлі та планово-економічний відділ: деревина, плита, зарплата, енергія, упаковка",
            "Логістика (DAP Вроцлав) та імпортна фурнітура, € на одиницю"],
    scales_mln=[0.5, 2, 5, 15], scales_p=[0.05, 0.15, 0.35, 0.60],
    events=EV_KEY, others=B_KEY,
    tree=dict(a_p=0.65, a1=(10.5, 12), a2=(3, -6), b_p=0.65, b1=3, b1_next=16, b2=0.5, b2_next=-2, c=1.5),
    mode=1,
)
VERSIONS = {
    "case-m2": dict(COMMON, stage="Кейс «Ясенка» — після розділу 2 (зустріч 2)", date="30.10.2026", s0=50.68,
                    options=None, appetite=None, flags=None, kri=None, hide_opts=True),
    "case-m3": dict(COMMON, stage="Кейс «Ясенка» — після розділу 3 (зустріч 3)", date="14.12.2026", s0=48.99,
                    options=OPT_KEY, appetite=(0.10, 5, -15), flags=[0, 0, 0, 0, 0], kri=None),
    "case-key": dict(COMMON, stage="Кейс «Ясенка» — ключ для викладача", date="14.12.2026", s0=48.99,
                     options=OPT_KEY, appetite=(0.10, 5, -15), flags=[1, 1, 1, 1, 0], kri=KRI_KEY),
    "template": dict(stage="Шаблон: паспорт ризиків рішення", company=None, date=None, ebitda=None, cash=None,
                     credit=None, rate=None, price=None, cur=None, s0=None, cycle=None, pay=None, fixed=None,
                     V=[(None,) * 3] * 4, V_note=[""] * 4, scales_mln=[None] * 4, scales_p=[0.05, 0.15, 0.35, 0.60],
                     events=[], others=[], tree=None, options=None, appetite=None, flags=None, kri=None, mode=1),
}


# ============================================================================ sheets
def sheet_intro(wb, v):
    ws = wb.active
    ws.title = "Інструкція"
    title(ws, "Паспорт ризиків рішення", v["stage"])
    rows = [
        ("Як влаштована книга", None),
        ("0_Дані", "Компанія, умови угоди, три оцінки (мінімум / найімовірніше / максимум) для невизначених змінних."),
        ("1_Реєстр", "Ризики у форматі «причина → подія → наслідок», бали 5×5, карта ризиків. "
                     "Таблиця А — ризики-події, які йдуть у Монте-Карло; таблиця Б — змінні та якісні ризики."),
        ("2_Модель", "Детермінований розрахунок за найімовірнішими значеннями + жовта колонка «що як». "
                     "Беззбитковий курс."),
        ("3_Чутливість", "Торнадо: яка змінна сильніше за інші хитає прибуток."),
        ("4_Дерево", "Дерево рішень: повний обсяг / поетапно (пілот) / відмова; цінність гнучкості."),
        ("5_Монте-Карло", "2 000 сценаріїв: розподіл прибутку, ймовірність збитку, P5, EaR, резерв ліквідності (CFaR)."),
        ("6_Рішення", "Апетит до ризику, варіанти реагування, порівняння на тих самих сценаріях, KRI."),
        ("7_Курс_НБУ", "Місячні курси EUR/UAH НБУ з 2015 р. та історичний VaR для різних вікон даних."),
        (None, None),
        ("Кольори", None),
        ("Жовті клітинки", "Вхідні дані — їх заповнюєте ви. Решта клітинок — формули, їх не редагуйте."),
        (None, None),
        ("Випадкові числа", None),
        ("0_Дані → C28", "1 = зафіксовані числа: у всіх слухачів однакові результати, зручно обговорювати. "
                         "0 = нові числа при кожному перерахунку (F9 в Excel, будь-яка зміна в Google Sheets): "
                         "видно, наскільки «шумить» Монте-Карло."),
        (None, None),
        ("Одиниці", "Гроші — у млн грн, якщо не вказано інше. Модель річна (12 місяців угоди)."),
    ]
    r = 4
    for a, b in rows:
        if a and b is None:
            ws.cell(row=r, column=1, value=a).font = SECTION
        elif a:
            ws.cell(row=r, column=1, value=a).font = BOLD
            c = ws.cell(row=r, column=2, value=b)
            c.alignment = WRAP
        r += 1
    for row in ws.iter_rows(min_col=1, max_col=1):
        if row[0].value == "Жовті клітинки":
            row[0].fill = F_INPUT
    widths(ws, {"A": 18, "B": 110})
    if v.get("company"):
        ws.cell(row=r + 1, column=1, value="Кейс").font = BOLD
        ws.cell(row=r + 1, column=2, value="Компанія, мережа та персонажі вигадані; курси валют — реальні дані НБУ.").font = NOTE


def sheet_data(wb, v):
    ws = wb.create_sheet("0_Дані")
    title(ws, "Вихідні дані", v["stage"])
    widths(ws, {"A": 4, "B": 58, "C": 14, "D": 16, "E": 14, "F": 70})

    ws["B4"] = "А. Компанія"; ws["B4"].font = SECTION
    put(ws, "B5", "Компанія / рішення"); put(ws, "C5", v["company"], inp=True)
    ws.merge_cells("C5:F5")
    put(ws, "B6", "Дата оцінки"); put(ws, "C6", v["date"], inp=True)
    put(ws, "B7", "EBITDA компанії за рік, млн грн (для шкал впливу)"); put(ws, "C7", v["ebitda"], MLN, inp=True)
    put(ws, "B8", "Грошові кошти, млн грн"); put(ws, "C8", v["cash"], MLN, inp=True)
    put(ws, "B9", "Невикористана кредитна лінія, млн грн"); put(ws, "C9", v["credit"], MLN, inp=True)
    put(ws, "B10", "Ставка за кредитом, % річних"); put(ws, "C10", v["rate"], PCT, inp=True)

    ws["B12"] = "Б. Умови угоди"; ws["B12"].font = SECTION
    put(ws, "B13", "Ціна за одиницю, у валюті угоди"); put(ws, "C13", v["price"], MLN, inp=True)
    put(ws, "B14", "Валюта угоди"); put(ws, "C14", v["cur"], inp=True)
    put(ws, "B15", "Поточний курс, грн за 1 од. валюти (НБУ)"); put(ws, "C15", v["s0"], RATE, inp=True)
    ws["F15"] = "Для угоди в гривнях поставте 1, а ціну й «валютні» витрати вкажіть у гривнях."; ws["F15"].font = NOTE
    put(ws, "B16", "Виробничий цикл і доставка, днів"); put(ws, "C16", v["cycle"], INT, inp=True)
    put(ws, "B17", "Строк оплати покупцем, днів після поставки"); put(ws, "C17", v["pay"], INT, inp=True)
    put(ws, "B18", "Додаткові постійні витрати угоди за рік, млн грн"); put(ws, "C18", v["fixed"], MLN, inp=True)

    ws["B20"] = "В. Невизначені змінні: три оцінки"; ws["B20"].font = SECTION
    head(ws, 21, ["Змінна", "Мінімум", "Найімовірніше", "Максимум", "Джерело оцінки / коментар"], col0=2)
    names = ["V1. Середній курс за рік, множник до поточного", "V2. Обсяг, одиниць за рік",
             "V3. Змінні витрати в гривнях, грн на одиницю", "V4. Змінні витрати у валюті, на одиницю"]
    fmts = ['0.000', INT, INT, MLN]
    for i in range(4):
        r = VROW[i + 1]
        put(ws, f"B{r}", names[i])
        for j, col in enumerate("CDE"):
            put(ws, f"{col}{r}", v["V"][i][j], fmts[i], inp=True)
        put(ws, f"F{r}", v["V_note"][i], wrap=True)

    ws["B27"] = "Г. Налаштування моделювання"; ws["B27"].font = SECTION
    put(ws, "B28", "Випадкові числа: 1 = зафіксовані, 0 = нові при кожному перерахунку", wrap=True)
    put(ws, "C28", v["mode"], INT, inp=True)
    put(ws, "B29", "Кількість сценаріїв Монте-Карло"); put(ws, "C29", NROWS, INT)
    dv = DataValidation(type="list", formula1='"0,1"', allow_blank=False); ws.add_data_validation(dv); dv.add("C28")
    ws.freeze_panes = "A4"


def sheet_register(wb, v):
    ws = wb.create_sheet("1_Реєстр")
    title(ws, "Реєстр ризиків", "Формат ризику: причина → подія → наслідок. Бали 1–5 за шкалами нижче; рейтинг = ймовірність × вплив.")
    widths(ws, {"A": 6, "B": 20, "C": 30, "D": 30, "E": 32, "F": 20, "G": 11, "H": 9, "I": 9, "J": 11,
                "K": 10, "L": 10, "M": 12, "N": 10, "O": 13, "P": 12, "Q": 13, "R": 34})

    # --- scales
    ws["A4"] = "Шкали оцінювання (за рік угоди)"; ws["A4"].font = SECTION
    head(ws, 5, ["Бал", "Вплив", "від, млн грн", "до, млн грн", "від, % EBITDA", "до, % EBITDA"], col0=1)
    head(ws, 5, ["Ймовірність", "від", "до"], col0=9)
    imp_names = ["Незначний", "Помірний", "Суттєвий", "Значний", "Критичний"]
    p_names = ["Малоймовірно", "Рідко", "Можливо", "Ймовірно", "Майже напевно"]
    th = v["scales_mln"]; tp = v["scales_p"]
    for k in range(5):
        r = 6 + k
        put(ws, f"A{r}", k + 1, INT)
        put(ws, f"B{r}", imp_names[k])
        put(ws, f"C{r}", 0 if k == 0 else f"=D{r-1}", MLN)
        if k < 4:
            put(ws, f"D{r}", th[k], MLN, inp=True)
        else:
            put(ws, f"D{r}", "більше")
        put(ws, f"E{r}", f"=IFERROR(C{r}/{d(EBITDA)},\"\")", PCT)
        put(ws, f"F{r}", f"=IFERROR(D{r}/{d(EBITDA)},\"\")" if k < 4 else "", PCT)
        put(ws, f"I{r}", p_names[k])
        put(ws, f"J{r}", 0 if k == 0 else f"=K{r-1}", PCT)
        put(ws, f"K{r}", tp[k] if k < 4 else 1, PCT, inp=k < 4)
    ws["A11"] = "Рейтинг: 1–4 низький · 5–9 середній · 10–14 високий · 15–25 критичний"; ws["A11"].font = NOTE

    # --- table A (events)
    ws["A13"] = "А. Ризики-події (до 10). Колонки K–O — кількісна оцінка: з неї Монте-Карло генерує, чи сталася подія і скільки вона коштувала"
    ws["A13"].font = SECTION
    headers_a = ["ID", "Категорія", "Причина", "Подія", "Наслідок", "Власник", "Ймовірність, бал", "Вплив, бал",
                 "Рейтинг", "Зона", "p, ймовірність за рік", "Вплив min, млн", "Найімовірніше, млн", "Вплив max, млн",
                 "Дод. тиск на ліквідність, млн", "Очікувана втрата, млн", "Стратегія", "Захід"]
    head(ws, 15, headers_a, height=45)
    ev = v["events"]
    for k in range(NEV):
        r = 16 + k
        e = ev[k] if k < len(ev) else None
        put(ws, f"A{r}", e[0] if e else f"R{k+1:02d}", bold=True)
        vals = (e[1:8] if e else (None,) * 7)
        for col, val in zip("BCDEFGH", vals):
            put(ws, f"{col}{r}", val, INT if col in "GH" else None, inp=True, wrap=col in "BCDEF")
        put(ws, f"I{r}", f'=IF(AND(N(G{r})>0,N(H{r})>0),G{r}*H{r},"")', INT)
        put(ws, f"J{r}", f'=IF(I{r}="","",IF(I{r}>=15,"Критичний",IF(I{r}>=10,"Високий",IF(I{r}>=5,"Середній","Низький"))))')
        q = e[8:13] if e else (None,) * 5
        put(ws, f"K{r}", q[0], PCT, inp=True)
        for col, val in zip("LMNO", q[1:]):
            put(ws, f"{col}{r}", val, MLN, inp=True)
        put(ws, f"P{r}", f"=N(K{r})*(N(L{r})+N(M{r})+N(N{r}))/3", MLN)
        put(ws, f"Q{r}", e[13] if e else None, inp=True)
        put(ws, f"R{r}", e[14] if e else None, inp=True, wrap=True)
    put(ws, "O26", "Разом:", bold=True)
    put(ws, "P26", "=SUM(P16:P25)", MLN, bold=True)

    # --- table B (variables, qualitative, opportunities)
    ws["A28"] = "Б. Інші ризики і можливості: змінні (V1–V4 в 0_Дані) та якісні"; ws["A28"].font = SECTION
    headers_b = ["ID", "Категорія", "Причина", "Подія", "Наслідок", "Власник", "Ймовірність, бал", "Вплив, бал",
                 "Рейтинг", "Зона", "Загроза / можливість", "Як враховано в моделі", "", "", "", "", "Стратегія", "Захід"]
    head(ws, 29, headers_b, height=45)
    ws.merge_cells("L29:P29")
    ob = v["others"]
    for k in range(NB):
        r = 30 + k
        e = ob[k] if k < len(ob) else None
        put(ws, f"A{r}", e[0] if e else f"B{k+1:02d}", bold=True)
        vals = (e[1:8] if e else (None,) * 7)
        for col, val in zip("BCDEFGH", vals):
            put(ws, f"{col}{r}", val, INT if col in "GH" else None, inp=True, wrap=col in "BCDEF")
        put(ws, f"I{r}", f'=IF(AND(N(G{r})>0,N(H{r})>0),G{r}*H{r},"")', INT)
        put(ws, f"J{r}", f'=IF(I{r}="","",IF(I{r}>=15,"Критичний",IF(I{r}>=10,"Високий",IF(I{r}>=5,"Середній","Низький"))))')
        put(ws, f"K{r}", e[8] if e else None, inp=True)
        put(ws, f"L{r}", e[9] if e else None, inp=True, wrap=True)
        ws.merge_cells(f"L{r}:P{r}")
        put(ws, f"Q{r}", e[10] if e else None, inp=True)
        put(ws, f"R{r}", e[11] if e else None, inp=True, wrap=True)

    # validations
    dv_score = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
    dv_strat = DataValidation(type="list", formula1='"Уникнути,Зменшити,Передати,Прийняти,Використати,Посилити"', allow_blank=True)
    dv_type = DataValidation(type="list", formula1='"Загроза,Можливість"', allow_blank=True)
    for dv in (dv_score, dv_strat, dv_type):
        ws.add_data_validation(dv)
    dv_score.add("G16:H25"); dv_score.add("G30:H39")
    dv_strat.add("Q16:Q25"); dv_strat.add("Q30:Q39")
    dv_type.add("K30:K39")

    # zone colouring of the rating columns
    for rng in ("I16:J25", "I30:J39"):
        top = rng.split(":")[0][1:]
        for lo_, key in ((15, "crit"), (10, "high"), (5, "mid"), (1, "low")):
            ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND(ISNUMBER($I{top}),$I{top}>={lo_})'],
                                                           fill=solid(ZONE_FILL[key]), stopIfTrue=True))

    # --- heat map
    ws["A42"] = "Карта ризиків: ID ризиків у клітинках (O.. — можливості)"; ws["A42"].font = SECTION
    put(ws, "B43", "Вплив ↓ / Ймовірність →", bold=True, wrap=True)
    for pj in range(1, 6):
        c = ws.cell(row=43, column=2 + pj, value=f"{pj}. {p_names[pj-1]}")
        c.fill, c.font, c.alignment, c.border = F_SUB, BOLD, CENTER, BOX
    for ii, imp in enumerate(range(5, 0, -1)):
        r = 44 + ii
        c = ws.cell(row=r, column=2, value=f"{imp}. {imp_names[imp-1]}")
        c.fill, c.font, c.alignment, c.border = F_SUB, BOLD, CENTER, BOX
        ws.row_dimensions[r].height = 42
        for pj in range(1, 6):
            col = COL(2 + pj)
            score = pj * imp
            zone = "crit" if score >= 15 else "high" if score >= 10 else "mid" if score >= 5 else "low"
            f = (f'=_xlfn.TEXTJOIN(", ",TRUE,IF(($G$16:$G$25={pj})*($H$16:$H$25={imp}),$A$16:$A$25,""),'
                 f'IF(($G$30:$G$39={pj})*($H$30:$H$39={imp}),$A$30:$A$39,""))')
            ws[f"{col}{r}"] = ArrayFormula(f"{col}{r}", f)
            cell = ws[f"{col}{r}"]
            cell.fill = solid(ZONE_FILL[zone])
            cell.alignment, cell.border, cell.font = CENTER, BOX, BOLD
    for col in "CDEFG":
        ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, 22)
    ws.freeze_panes = "B4"


def sheet_model(wb):
    ws = wb.create_sheet("2_Модель")
    title(ws, "Модель угоди: детермінований розрахунок",
          "Колонка C — найімовірніші значення з 0_Дані. Колонка D — ваш сценарій «що як»: перепишіть жовті клітинки числами.")
    widths(ws, {"A": 4, "B": 58, "C": 18, "D": 18, "E": 60})
    head(ws, 4, ["Показник", "Найімовірніші значення", "Ваш сценарій", "Як рахується"], col0=2)
    rows = [
        (5, "Середній курс, грн за 1 од. валюти", f"={d(S0)}*{d('$D$22')}", RATE, "поточний курс × V1"),
        (6, "Обсяг, одиниць за рік", f"={d('$D$23')}", INT, "V2"),
        (7, "Змінні витрати в гривнях, грн на одиницю", f"={d('$D$24')}", INT, "V3"),
        (8, "Змінні витрати у валюті, на одиницю", f"={d('$D$25')}", MLN, "V4"),
    ]
    for r, lab, f, fmt, how in rows:
        put(ws, f"B{r}", lab); put(ws, f"C{r}", f, fmt); put(ws, f"D{r}", f"=C{r}", fmt, inp=True); put(ws, f"E{r}", how)
    calc = [
        (10, "Виручка, млн грн", "={c}6*{P}*{c}5/1e6", MLN, "обсяг × ціна × курс"),
        (11, "Змінні витрати, млн грн", "={c}6*({c}7+{c}8*{c}5)/1e6", MLN, "обсяг × (грн-витрати + валютні × курс)"),
        (12, "Маржинальний дохід, млн грн", "={c}10-{c}11", MLN, ""),
        (13, "Маржинальність, %", "=IFERROR({c}12/{c}10,0)", PCT, ""),
        (14, "Додаткові постійні витрати, млн грн", "={F}", MLN, "0_Дані"),
        (15, "Оборотний капітал, млн грн", "={c}6/12*({c}7+{c}8*{c}5)*({CY}+{PA})/30/1e6", MLN,
         "місячні витрати × (цикл + строк оплати) / 30"),
        (16, "Вартість фінансування, млн грн", "={c}15*{RT}", MLN, "оборотний капітал × ставка"),
        (17, "Прибуток до ризиків-подій, млн грн", "={c}12-{c}14-{c}16", MLN, ""),
        (18, "Очікувані втрати від ризиків-подій, млн грн", f"={R}$P$26", MLN, "сума p × середній вплив з реєстру"),
        (19, "Прибуток угоди за цих значень, млн грн", "={c}17-{c}18", MLN, "ризики-події — як очікувані втрати"),
        (21, "Резерв ліквідності до ризиків-подій, млн грн", "={CA}+{CR}-{c}15", MLN, "гроші + кредитна лінія − оборотний капітал"),
        (22, "Беззбитковий курс, грн за 1 од. валюти",
         "=IFERROR((({F}+{c}18)*1e6/{c}6+{c}7*(1+{RT}*({CY}+{PA})/360))/({P}-{c}8*(1+{RT}*({CY}+{PA})/360)),\"\")",
         RATE, "курс, за якого рядок 19 = 0"),
        (23, "Запас до беззбиткового курсу, %", "=IFERROR(1-{c}22/{c}5,\"\")", PCT, "на скільки може впасти курс"),
    ]
    sub = dict(P=d(PRICE), F=d(FIXED), CY=d(CYCLE), PA=d(PAY), RT=d(RATEC), CA=d(CASH), CR=d(CREDIT))
    for r, lab, f, fmt, how in calc:
        put(ws, f"B{r}", lab, bold=r in (19, 21, 22))
        for col in "CD":
            put(ws, f"{col}{r}", f.format(c=col, **sub), fmt, bold=r in (19, 21, 22))
        put(ws, f"E{r}", how)
    ws["B25"] = ("Увага: найімовірніші значення ≠ середній результат. Якщо оцінки асиметричні (погані відхилення більші за "
                 "хороші), середній прибуток у 5_Монте-Карло буде нижчим за рядок 19.")
    ws["B25"].font = NOTE


def profit_expr(fx, q, vcu, vce, el):
    """Closed-form deal profit (mln UAH) for the sensitivity sheet."""
    P, F, CY, PA, RT = d(PRICE), d(FIXED), d(CYCLE), d(PAY), d(RATEC)
    return (f"{q}*({P}*{fx}-{vcu}-{vce}*{fx})/1e6-{F}-{q}/12*({vcu}+{vce}*{fx})*({CY}+{PA})/30/1e6*{RT}-{el}")


def sheet_sensitivity(wb):
    ws = wb.create_sheet("3_Чутливість")
    title(ws, "Аналіз чутливості (торнадо)",
          "Кожна змінна по черзі набуває мінімального й максимального значення, решта — найімовірніших. Ризики-події — як очікувані втрати.")
    widths(ws, {"A": 4, "B": 50, "C": 13, "D": 13, "E": 16, "F": 16, "G": 12, "H": 8})
    head(ws, 4, ["Змінна", "Мінімум", "Максимум", "Прибуток при мінімумі", "Прибуток при максимумі", "Розмах", "Ранг"], col0=2)
    mode = {1: f"{d(S0)}*{d('$D$22')}", 2: d("$D$23"), 3: d("$D$24"), 4: d("$D$25")}
    lo = {1: f"{d(S0)}*{d('$C$22')}", 2: d("$C$23"), 3: d("$C$24"), 4: d("$C$25")}
    hi = {1: f"{d(S0)}*{d('$E$22')}", 2: d("$E$23"), 3: d("$E$24"), 4: d("$E$25")}
    names = ["V1. Курс", "V2. Обсяг", "V3. Змінні витрати в грн", "V4. Змінні витрати у валюті"]
    el = f"{R}$P$26"
    for i in range(1, 5):
        r = 4 + i
        put(ws, f"B{r}", names[i - 1])
        put(ws, f"C{r}", f"={d('$C$'+str(VROW[i]))}", RATE if i == 1 else INT)
        put(ws, f"D{r}", f"={d('$E$'+str(VROW[i]))}", RATE if i == 1 else INT)
        for col, src in (("E", lo), ("F", hi)):
            args = {k: (src[k] if k == i else mode[k]) for k in range(1, 5)}
            put(ws, f"{col}{r}", "=" + profit_expr(args[1], args[2], args[3], args[4], el), MLN)
        put(ws, f"G{r}", f"=ABS(F{r}-E{r})", MLN)
        put(ws, f"H{r}", f"=RANK(G{r},$G$5:$G$8,1)+COUNTIF($G$5:G{r},G{r})-1", INT)
    put(ws, "B10", "Базовий прибуток (найімовірніші значення), млн грн", bold=True)
    put(ws, "C10", "=" + profit_expr(mode[1], mode[2], mode[3], mode[4], el), MLN, bold=True)

    ws["B12"] = "Для діаграми (відсортовано: найбільший розмах — угорі)"; ws["B12"].font = SECTION
    head(ws, 13, ["Змінна", "Зміна при мінімумі", "Зміна при максимумі"], col0=2)
    for k in range(1, 5):
        r = 13 + k
        put(ws, f"B{r}", f"=INDEX($B$5:$B$8,MATCH({k},$H$5:$H$8,0))")
        put(ws, f"C{r}", f"=INDEX($E$5:$E$8,MATCH({k},$H$5:$H$8,0))-$C$10", MLN)
        put(ws, f"D{r}", f"=INDEX($F$5:$F$8,MATCH({k},$H$5:$H$8,0))-$C$10", MLN)
    ch = BarChart()
    ch.type, ch.grouping, ch.overlap = "bar", "clustered", 100
    ch.title = "Торнадо: відхилення прибутку від базового, млн грн"
    ch.add_data(Reference(ws, min_col=3, max_col=4, min_row=13, max_row=17), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=2, min_row=14, max_row=17))
    ch.height, ch.width = 9, 18
    ch.x_axis.delete = False; ch.y_axis.delete = False
    ch.x_axis.tickLblPos = "low"
    ch.y_axis.number_format = "0"
    ch.legend.position = "t"
    ch.varyColors = False
    for s_, col in zip(ch.series, ("8FAADC", "1F3864")):
        s_.invertIfNegative = False
        paint(s_, col)
    ws.add_chart(ch, "B20")


def sheet_tree(wb, v):
    ws = wb.create_sheet("4_Дерево")
    title(ws, "Дерево рішень", "Очікувана цінність (EV), млн грн. Жовті клітинки — оцінки. У вузлах рішення обирається більше значення (MAX).")
    widths(ws, {"A": 4, "B": 30, "C": 52, "D": 13, "E": 16, "F": 16, "G": 14, "H": 14})
    head(ws, 4, ["Альтернатива", "Подія / наступне рішення", "Ймовірність", "Результат першого етапу",
                 "Подальша цінність", "Виграш гілки", "EV альтернативи"], col0=2, height=32)
    t = v["tree"] or {}
    g = lambda k, i=None: (t.get(k) if i is None else t.get(k)[i]) if t else None
    case = bool(t)
    labA = "А. Повний обсяг зараз" if not case else "А. Повний контракт зараз"
    labB = "Б. Поетапно (пілот)" if not case else "Б. Пілот 6 місяців"
    labC = "В. Відмовитися" if not case else "В. Відмовитися"
    put(ws, "B5", labA, bold=True)
    put(ws, "C5", "Сприятливий результат" if not case else "Рік без серйозних збоїв → Hemvist розширює контракт на CZ/SK", wrap=True)
    put(ws, "D5", g("a_p"), PCT, inp=True); put(ws, "E5", g("a1", 0), MLN, inp=True); put(ws, "F5", g("a1", 1), MLN, inp=True)
    put(ws, "G5", "=N(E5)+N(F5)", MLN)
    put(ws, "C6", "Несприятливий результат" if not case else "Рік із серйозними збоями → мережа не продовжує, репутаційні втрати", wrap=True)
    put(ws, "D6", "=1-D5", PCT); put(ws, "E6", g("a2", 0), MLN, inp=True); put(ws, "F6", g("a2", 1), MLN, inp=True)
    put(ws, "G6", "=N(E6)+N(F6)", MLN)
    put(ws, "H5", "=D5*G5+D6*G6", MLN, bold=True)

    put(ws, "B8", labB, bold=True)
    put(ws, "C8", "Пілот успішний", wrap=True); put(ws, "D8", g("b_p"), PCT, inp=True)
    put(ws, "E8", g("b1"), MLN, inp=True); put(ws, "F8", "=MAX(F9:F10)", MLN); put(ws, "G8", "=N(E8)+F8", MLN)
    put(ws, "C9", "   ↳ далі: повний обсяг" if not case else "   ↳ далі: повний контракт з наступного сезону")
    put(ws, "F9", g("b1_next"), MLN, inp=True)
    put(ws, "C10", "   ↳ далі: зупинитися"); put(ws, "F10", 0 if case else None, MLN, inp=True)
    put(ws, "C11", "Пілот невдалий", wrap=True); put(ws, "D11", "=1-D8", PCT)
    put(ws, "E11", g("b2"), MLN, inp=True); put(ws, "F11", "=MAX(F12:F13)", MLN); put(ws, "G11", "=N(E11)+F11", MLN)
    put(ws, "C12", "   ↳ далі: все одно повний обсяг" if not case else "   ↳ далі: все одно повний контракт")
    put(ws, "F12", g("b2_next"), MLN, inp=True)
    put(ws, "C13", "   ↳ далі: зупинитися"); put(ws, "F13", 0 if case else None, MLN, inp=True)
    put(ws, "H8", "=D8*G8+D11*G11", MLN, bold=True)

    put(ws, "B15", labC, bold=True)
    put(ws, "C15", "Статус-кво" if not case else "Вільна потужність — під внутрішні замовлення", wrap=True)
    put(ws, "D15", 1, PCT); put(ws, "E15", g("c"), MLN, inp=True); put(ws, "F15", 0, MLN); put(ws, "G15", "=N(E15)+F15", MLN)
    put(ws, "H15", "=G15", MLN, bold=True)

    put(ws, "B17", "Найкраща альтернатива за EV", bold=True)
    put(ws, "C17", '=IF(H5>=MAX(H8,H15),B5,IF(H8>=H15,B8,B15))', bold=True)
    put(ws, "B18", "Різниця EV: А мінус Б, млн грн"); put(ws, "C18", "=H5-H8", MLN)
    put(ws, "B19", "Цінність можливості зупинитися після невдалого пілоту, млн грн", wrap=True)
    put(ws, "C19", "=F11-N(F12)", MLN)
    put(ws, "B20", "Найгірша гілка: А / Б, млн грн"); put(ws, "C20", "=MIN(G5:G6)", MLN); put(ws, "D20", "=MIN(G8,G11)", MLN)
    ws.row_dimensions[19].height = 30


def sheet_mc(wb, v):
    ws = wb.create_sheet("5_Монте-Карло")
    title(ws, "Монте-Карло: 2 000 сценаріїв угоди",
          "Кожен рядок нижче (з 31-го) — один можливий рік угоди. Ризики-події стаються, якщо випадкове число < p. "
          "Усі варіанти реагування рахуються на тих самих сценаріях.")
    rng = lambda col: f"${col}${MC_FIRST}:${col}${MC_LAST}"
    stats = [
        (4, "Кількість сценаріїв", f"=COUNT({rng('AN')})", INT),
        (5, "Середній прибуток, млн грн", f"=AVERAGE({rng('AN')})", MLN),
        (6, "Ймовірність збитку", f"=COUNTIF({rng('AN')},\"<0\")/F4", PCT),
        (7, "P5 прибутку: у 5% сценаріїв гірше, млн грн", f"=PERCENTILE({rng('AN')},0.05)", MLN),
        (8, "EaR = середній − P5, млн грн", "=F5-F7", MLN),
        (9, "P1 прибутку: раз на 100, млн грн", f"=PERCENTILE({rng('AN')},0.01)", MLN),
        (10, "Середнє в 5% найгірших сценаріїв (ES), млн грн", f"=AVERAGEIF({rng('AN')},\"<=\"&F7)", MLN),
        (11, "P5 резерву ліквідності (CFaR), млн грн", f"=PERCENTILE({rng('AO')},0.05)", MLN),
        (12, "Ймовірність, що резерв ліквідності < 0", f"=COUNTIF({rng('AO')},\"<0\")/F4", PCT),
    ]
    put(ws, "B3", "Без заходів реагування", bold=True, box=False)
    for r, lab, f, fmt in stats:
        put(ws, f"B{r}", lab)
        ws.merge_cells(f"B{r}:E{r}")
        put(ws, f"F{r}", f, fmt, bold=r in (5, 6, 7, 11))
    ws["B14"] = "Порівняння заходів — на аркуші 6_Рішення."; ws["B14"].font = NOTE

    # histogram: 20 bins from P1 to the maximum; the first bin also collects everything below P1
    put(ws, "H3", "Гістограма прибутку", bold=True, box=False)
    head(ws, 4, ["від", "до", "сценаріїв", "середина"], col0=8)
    put(ws, "H26", "крок"); put(ws, "I26", f"=IFERROR((MAX({rng('AN')})-PERCENTILE({rng('AN')},0.01))/20,0)", MLN)
    put(ws, "H27", "старт"); put(ws, "I27", f"=PERCENTILE({rng('AN')},0.01)", MLN)
    for k in range(20):
        r = 5 + k
        put(ws, f"H{r}", f"=$I$27+{k}*$I$26", '0.0')
        put(ws, f"I{r}", f"=H{r}+$I$26", '0.0')
        if k == 0:
            put(ws, f"J{r}", f"=COUNTIF({rng('AN')},\"<\"&I{r})", INT)
        else:
            op = "<=" if k == 19 else "<"
            put(ws, f"J{r}", f"=COUNTIFS({rng('AN')},\">=\"&H{r},{rng('AN')},\"{op}\"&I{r})", INT)
        put(ws, f"K{r}", f"=ROUND((H{r}+I{r})/2,1)", '0.0')
    ws["H28"] = "Перший стовпчик містить і всі сценарії, гірші за P1 (воєнний «хвіст»)."; ws["H28"].font = NOTE
    ch = BarChart()
    ch.type, ch.gapWidth = "col", 10
    ch.title = "Розподіл прибутку угоди, млн грн (без заходів)"
    ch.add_data(Reference(ws, min_col=10, min_row=4, max_row=24), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=11, min_row=5, max_row=24))
    ch.legend = None
    ch.height, ch.width = 8.5, 17
    ch.x_axis.delete = False; ch.y_axis.delete = False
    no_vary(ch, "2E75B6")
    ws.add_chart(ch, "M3")

    # simulation table
    cols = ["№"] + [f"U{i}" for i in range(1, 5)] + ["Курс", "Обсяг", "Витрати грн/од", "Витрати вал/од"]
    cols += [f"Uocc R{j:02d}" for j in range(1, NEV + 1)] + [f"Uimp R{j:02d}" for j in range(1, NEV + 1)]
    cols += [f"Вплив R{j:02d}" for j in range(1, NEV + 1)]
    cols += ["Прибуток: без заходів", "Ліквідність: без заходів"]
    opt_labels = [f"T{k}" for k in range(1, NOPT + 1)] + ["Пакет"]
    for lab in opt_labels:
        cols += [f"Прибуток: {lab}", f"Ліквідність: {lab}"]
    head(ws, MC_HEAD, cols, height=42)
    ws.cell(row=MC_HEAD - 1, column=1, value="Сценарії (не редагуйте)").font = SECTION

    P, F, CY, PA, RT, CA, CR, S0_ = d(PRICE), d(FIXED), d(CYCLE), d(PAY), d(RATEC), d(CASH), d(CREDIT), d(S0)
    MOD = d(MODE)
    occ0, occ1 = COL(10), COL(9 + NEV)            # J..S
    imp_u0 = COL(10 + NEV)                        # T
    eff0, eff1 = COL(10 + 2 * NEV), COL(9 + 3 * NEV)   # AD..AM
    base_col = 10 + 3 * NEV                       # AN
    for i in range(NROWS):
        r = MC_FIRST + i
        ur = i + 2  # row in _U
        ws.cell(row=r, column=1, value=i + 1)
        for k in range(4):
            ws.cell(row=r, column=2 + k, value=f"=IF({MOD}=1,{U_}{COL(1+k)}{ur},RAND())")
        vfx = tri(f"B{r}", d("$C$22"), d("$D$22"), d("$E$22"))
        ws.cell(row=r, column=6, value=f"={S0_}*{vfx}")
        ws.cell(row=r, column=7, value="=" + tri(f"C{r}", d("$C$23"), d("$D$23"), d("$E$23")))
        ws.cell(row=r, column=8, value="=" + tri(f"D{r}", d("$C$24"), d("$D$24"), d("$E$24")))
        ws.cell(row=r, column=9, value="=" + tri(f"E{r}", d("$C$25"), d("$D$25"), d("$E$25")))
        for j in range(NEV):
            ws.cell(row=r, column=10 + j, value=f"=IF({MOD}=1,{U_}{COL(5+j)}{ur},RAND())")
            ws.cell(row=r, column=10 + NEV + j, value=f"=IF({MOD}=1,{U_}{COL(5+NEV+j)}{ur},RAND())")
            rr = 16 + j
            ws.cell(row=r, column=10 + 2 * NEV + j,
                    value="=" + tri(f"{COL(10+NEV+j)}{r}", f"N({R}$L${rr})", f"N({R}$M${rr})", f"N({R}$N${rr})"))
        occ = f"$J{r}:${occ1}{r}"
        eff = f"$AD{r}:${eff1}{r}"
        unit = f"($H{r}+$I{r}*$F{r})"
        margin = f"$G{r}*({P}*$F{r}-$H{r}-$I{r}*$F{r})/1e6"
        for k in range(NOPT + 2):  # 0 = base, 1..5 options, 6 = package
            cr = 3 + k  # row in _calc
            peff = f"{C_}$B${cr}:$K${cr}"
            im = f"{C_}$L${cr}:$U${cr}"
            pay = f"{C_}$V${cr}"
            wc = f"$G{r}/12*{unit}*({CY}+{pay})/30/1e6"
            loss = f"SUMPRODUCT(--({occ}<{peff}),{eff},{im})"
            xliq = f"SUMPRODUCT(--({occ}<{peff}),{C_}$B$2:$K$2)"
            prof = (f"={margin}-{F}-{wc}*{RT}-{loss}-{C_}$W${cr}-{C_}$X${cr}*$G{r}*{P}*$F{r}/1e6"
                    f"+({C_}$Z${cr}-{C_}$Y${cr}*$F{r})/1e6-{C_}$AA${cr}*{S0_}/1e6")
            liq = f"={CA}+{CR}-{wc}-{loss}-{xliq}-{C_}$W${cr}-{C_}$AB${cr}*{S0_}/1e6"
            ws.cell(row=r, column=base_col + 2 * k, value=prof)
            ws.cell(row=r, column=base_col + 2 * k + 1, value=liq)
        for c in range(2, base_col + 2 * (NOPT + 2)):
            ws.cell(row=r, column=c).number_format = '0.000' if c < 10 + 3 * NEV else MLN
        ws.cell(row=r, column=6).number_format = RATE
        ws.cell(row=r, column=7).number_format = INT
        ws.cell(row=r, column=8).number_format = INT
    ws.column_dimensions["A"].width = 6
    for c in range(2, base_col + 2 * (NOPT + 2)):
        ws.column_dimensions[COL(c)].width = 11
    if v.get("hide_opts"):
        for c in range(base_col + 2, base_col + 2 * (NOPT + 2)):
            ws.column_dimensions[COL(c)].hidden = True


def sheet_decision(wb, v):
    ws = wb.create_sheet("6_Рішення")
    title(ws, "Рішення: апетит до ризику, заходи, KRI",
          "Заходи порівнюються на тих самих 2 000 сценаріях. Пакет — заходи з 1 у колонці N.")
    widths(ws, {"A": 5, "B": 52, "C": 20, "D": 12, "E": 12, "F": 12, "G": 13, "H": 12, "I": 12, "J": 12,
                "K": 12, "L": 12, "M": 14, "N": 10, "O": 60})
    ws["A4"] = "А. Апетит до ризику (рішення ради директорів)"; ws["A4"].font = SECTION
    ap = v["appetite"] or (None, None, None)
    put(ws, "B5", "1. Максимальна ймовірність збитку"); put(ws, "C5", ap[0], PCT, inp=True)
    put(ws, "B6", "2. Мінімальний P5 резерву ліквідності, млн грн"); put(ws, "C6", ap[1], MLN, inp=True)
    put(ws, "B7", "3. Мінімальний P1 прибутку, млн грн (збиток раз на 100)"); put(ws, "C7", ap[2], MLN, inp=True)

    ws["A9"] = "Б. Варіанти реагування"; ws["A9"].font = SECTION
    head(ws, 10, ["ID", "Захід", "Стратегія", "Вартість, млн грн", "Вартість, % виручки", "Новий строк оплати, днів",
                  "Частка валютної виручки під форвардом", "Форвардний курс", "Комісія форварду", "Гарантійний депозит",
                  "На який ризик діє (ID)", "Множник ймовірності", "Множник впливу", "У пакеті (1/0)", "Опис"],
         height=58)
    opts = v["options"] or []
    flags = v["flags"] or [None] * NOPT
    for k in range(NOPT):
        r = 11 + k
        o = opts[k] if k < len(opts) else None
        put(ws, f"A{r}", o[0] if o else f"T{k+1}", bold=True)
        put(ws, f"B{r}", o[1] if o else None, inp=True, wrap=True)
        put(ws, f"C{r}", o[2] if o else None, inp=True)
        put(ws, f"D{r}", o[3] if o else None, MLN, inp=True)
        put(ws, f"E{r}", o[4] if o else None, PCT, inp=True)
        put(ws, f"F{r}", o[5] if o else None, INT, inp=True)
        put(ws, f"G{r}", o[6] if o else None, PCT, inp=True)
        put(ws, f"H{r}", o[7] if o else None, RATE, inp=True)
        put(ws, f"I{r}", o[8] if o else None, '0.0%', inp=True)
        put(ws, f"J{r}", o[9] if o else None, PCT, inp=True)
        put(ws, f"K{r}", o[10] if o else None, inp=True)
        put(ws, f"L{r}", o[11] if o else None, '0.00', inp=True)
        put(ws, f"M{r}", o[12] if o else None, '0.00', inp=True)
        put(ws, f"N{r}", flags[k], INT, inp=True)
        put(ws, f"O{r}", o[13] if o else None, inp=True, wrap=True)
        ws.row_dimensions[r].height = 30
    dvt = DataValidation(type="list", formula1=f"={R}$A$16:$A$25", allow_blank=True)
    dvf = DataValidation(type="list", formula1='"0,1"', allow_blank=True)
    ws.add_data_validation(dvt); ws.add_data_validation(dvf)
    dvt.add("K11:K15"); dvf.add("N11:N15")
    ws["B16"] = ("Множник 0,2 = захід залишає 20% впливу; множник ймовірності 0 = ризик повністю переданий. "
                 "Форвард: прибуток/збиток = обсяг форварду × (форвардний курс − фактичний курс).")
    ws["B16"].font = NOTE

    ws["A18"] = "В. Результати (ті самі сценарії для всіх варіантів)"; ws["A18"].font = SECTION
    head(ws, 19, ["", "Варіант", "Середній прибуток, млн", "Зміна до «без заходів»", "Ймовірність збитку",
                  "P5 прибутку", "EaR (середній − P5)", "P1 прибутку", "P5 ліквідності (CFaR)",
                  "Критерій 1", "Критерій 2", "Критерій 3", "Висновок"], height=45)
    base_col = 10 + 3 * NEV
    labels = ["Без заходів"] + [f"=IF(B{11+k}=\"\",\"{'T'+str(k+1)}\",A{11+k}&\". \"&B{11+k})" for k in range(NOPT)] + ["Пакет (обрані заходи)"]
    for k in range(NOPT + 2):
        r = 20 + k
        pc, lc = COL(base_col + 2 * k), COL(base_col + 2 * k + 1)
        pr = f"{MC}${pc}${MC_FIRST}:${pc}${MC_LAST}"
        lq = f"{MC}${lc}${MC_FIRST}:${lc}${MC_LAST}"
        put(ws, f"B{r}", labels[k], bold=k in (0, NOPT + 1))
        put(ws, f"C{r}", f"=AVERAGE({pr})", MLN)
        put(ws, f"D{r}", f"=C{r}-$C$20", MLN)
        put(ws, f"E{r}", f"=COUNTIF({pr},\"<0\")/COUNT({pr})", PCT)
        put(ws, f"F{r}", f"=PERCENTILE({pr},0.05)", MLN)
        put(ws, f"G{r}", f"=C{r}-F{r}", MLN)
        put(ws, f"H{r}", f"=PERCENTILE({pr},0.01)", MLN)
        put(ws, f"I{r}", f"=PERCENTILE({lq},0.05)", MLN)
        put(ws, f"J{r}", f'=IF($C$5="","—",IF(E{r}<=$C$5,"✓","✗"))')
        put(ws, f"K{r}", f'=IF($C$6="","—",IF(I{r}>=$C$6,"✓","✗"))')
        put(ws, f"L{r}", f'=IF($C$7="","—",IF(H{r}>=$C$7,"✓","✗"))')
        put(ws, f"M{r}", f'=IF(OR($C$5="",$C$6="",$C$7=""),"—",IF(AND(J{r}="✓",K{r}="✓",L{r}="✓"),"ПРИЙНЯТНО","НІ"))', bold=True)
        for col in "JKLM":
            ws[f"{col}{r}"].alignment = CENTER
    for rng_ in ("J20:M26",):
        for val, col in (('"✓"', "C6EFCE"), ('"ПРИЙНЯТНО"', "C6EFCE"), ('"✗"', "FFC7CE"), ('"НІ"', "FFC7CE")):
            ws.conditional_formatting.add(rng_, CellIsRule(operator="equal", formula=[val], fill=solid(col)))

    ws["A29"] = "Г. Ключові індикатори ризику (KRI)"; ws["A29"].font = SECTION
    head(ws, 30, ["", "KRI", "Ризик (ID)", "Поточне значення", "Поріг «увага»", "Поріг «дія»", "Відповідальний", "", "", "", "", "", "", "", "Дія при перетині порогу «дія»"], height=32)
    ws.merge_cells("G30:N30")
    kri = v["kri"] or []
    for k in range(6):
        r = 31 + k
        e = kri[k] if k < len(kri) else None
        put(ws, f"B{r}", e[0] if e else None, inp=True, wrap=True)
        put(ws, f"C{r}", e[1] if e else None, inp=True)
        put(ws, f"D{r}", e[2] if e else None, inp=True)
        put(ws, f"E{r}", e[3] if e else None, inp=True)
        put(ws, f"F{r}", e[4] if e else None, inp=True)
        put(ws, f"G{r}", e[5] if e else None, inp=True)
        ws.merge_cells(f"G{r}:N{r}")
        put(ws, f"O{r}", e[6] if e else None, inp=True, wrap=True)
        ws.row_dimensions[r].height = 30


def sheet_nbu(wb, v):
    ws = wb.create_sheet("7_Курс_НБУ")
    title(ws, "Курс EUR/UAH (НБУ) та історичний VaR",
          "Офіційний курс НБУ на кінець місяця (грудень 2026 — на 14.12.2026). Джерело: bank.gov.ua.")
    widths(ws, {"A": 12, "B": 10, "C": 11, "D": 10, "E": 10, "F": 10, "G": 11, "H": 10, "I": 10, "J": 10,
                "L": 50, "M": 14, "N": 14, "O": 14})
    rows = list(csv.DictReader(open(HERE / "nbu_eur_monthly.csv", encoding="utf-8")))
    first = 6
    last = first + len(rows) - 1
    head(ws, 5, ["Дата", "Курс", "Зміна за 1 міс.", "1 міс.: вікно 1", "1 міс.: вікно 2", "1 міс.: вікно 3",
                 "Зміна за 12 міс.", "12 міс.: вікно 1", "12 міс.: вікно 2", "12 міс.: вікно 3"], col0=1, height=45)
    for i, row in enumerate(rows):
        r = first + i
        y, m, dd = map(int, row["date"].split("-"))
        ws.cell(row=r, column=1, value=date(y, m, dd)).number_format = "dd.mm.yyyy"
        ws.cell(row=r, column=2, value=float(row["rate"])).number_format = '0.0000'
        if i > 0:
            ws.cell(row=r, column=3, value=f"=B{r}/B{r-1}-1").number_format = '0.00%'
            for w in range(3):
                ws.cell(row=r, column=4 + w, value=f'=IF(A{r}>$M${8+w},C{r},"")').number_format = '0.00%'
        if i > 11:
            ws.cell(row=r, column=7, value=f"=B{r}/B{r-12}-1").number_format = '0.00%'
            for w in range(3):
                ws.cell(row=r, column=8 + w, value=f'=IF(A{r-12}>=$M${8+w},G{r},"")').number_format = '0.00%'

    put(ws, "L4", "Параметри", bold=True, box=False)
    put(ws, "L6", "Валютна виручка за місяць, од. валюти")
    put(ws, "M6", f"=IFERROR({d('$D$23')}/12*{d(PRICE)},0)", INT)
    put(ws, "L7", "Початок вікна даних:", bold=True)
    starts = [(2015, 1, 31), (2017, 12, 31), (2023, 9, 30)]
    labels = ["Вікно 1: з 2015 р. (криза 2015, фіксація курсу 2022)", "Вікно 2: з 2018 р.",
              "Вікно 3: з жовтня 2023 (режим керованої гнучкості)"]
    for w in range(3):
        put(ws, f"L{8+w}", labels[w])
        put(ws, f"M{8+w}", date(*starts[w]), "dd.mm.yyyy", inp=True)

    head(ws, 12, ["Горизонт 1 місяць", "Вікно 1", "Вікно 2", "Вікно 3"], col0=12)
    m_lines = [
        ("Кількість спостережень", "=COUNT({c})", INT),
        ("P5 зміни курсу", "=PERCENTILE({c},0.05)", '0.00%'),
        ("Найгірша зміна", "=MIN({c})", '0.00%'),
        ("Стандартне відхилення", "=STDEV({c})", '0.00%'),
        ("Історичний VaR 95%, млн грн", f"=-PERCENTILE({{c}},0.05)*$M$6*{d(S0)}/1e6", MLN),
        ("Параметричний VaR 95% (1,65σ), млн грн", f"=1.65*STDEV({{c}})*$M$6*{d(S0)}/1e6", MLN),
    ]
    y_lines = [
        ("Кількість спостережень (перекриваються)", "=COUNT({c})", INT),
        ("P5 зміни курсу", "=PERCENTILE({c},0.05)", '0.00%'),
        ("Найгірша зміна", "=MIN({c})", '0.00%'),
        ("Історичний VaR 95% на річну виручку, млн грн", f"=-PERCENTILE({{c}},0.05)*12*$M$6*{d(S0)}/1e6", MLN),
    ]
    def block(r0, lines, col0):
        for i, (lab, f, fmt) in enumerate(lines):
            r = r0 + i
            put(ws, f"L{r}", lab, bold="VaR" in lab)
            for w in range(3):
                colw = COL(col0 + w)
                put(ws, f"{COL(13+w)}{r}", f.format(c=f"${colw}${first}:${colw}${last}"), fmt, bold="VaR" in lab)
    block(13, m_lines, 4)
    head(ws, 20, ["Горизонт 12 місяців", "Вікно 1", "Вікно 2", "Вікно 3"], col0=12)
    block(21, y_lines, 8)
    ws["L26"] = ("Історичний VaR: «наскільки курс падав у 5% найгірших випадків за обране вікно». Змініть початок вікна — "
                 "і VaR зміниться: результат залежить від того, яке минуле ви вважаєте схожим на майбутнє. "
                 "Від'ємний VaR означає, що у вибраному вікні гривня за 12 місяців майже ніколи не зміцнювалася.")
    ws["L26"].alignment = WRAP; ws["L26"].font = NOTE
    ws.merge_cells("L26:O30")

    ch = LineChart()
    ch.title = "EUR/UAH, офіційний курс НБУ (кінець місяця)"
    ch.add_data(Reference(ws, min_col=2, min_row=5, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    ch.legend = None
    ch.height, ch.width = 8, 18
    ch.x_axis.number_format = "mm.yyyy"
    ch.y_axis.number_format = "0"
    ch.x_axis.delete = False; ch.y_axis.delete = False
    no_vary(ch, "1F3864", line_only=True)
    ws.add_chart(ch, "L32")
    ws.freeze_panes = "A6"


def sheet_uniforms(wb):
    ws = wb.create_sheet("_U")
    rng = np.random.default_rng(SEED)
    var = rng.random((NROWS, 4)); occ = rng.random((NROWS, NEV)); imp = rng.random((NROWS, NEV))
    allu = np.hstack([var, occ, imp])
    ws.append([f"U{i+1}" for i in range(allu.shape[1])])
    for row in allu:
        ws.append([float(x) for x in row])
    ws.sheet_state = "hidden"


def sheet_calc(wb):
    ws = wb.create_sheet("_calc")
    ws["A1"] = "Службовий аркуш: ефективні параметри для кожного варіанта (не редагуйте)"
    ws["A2"] = "дод. ліквідність"
    for j in range(NEV):
        ws.cell(row=2, column=2 + j, value=f"=N({R}$O${16+j})")
    hdr = (["варіант"] + [f"p_eff R{j+1:02d}" for j in range(NEV)] + [f"im R{j+1:02d}" for j in range(NEV)]
           + ["строк оплати", "вартість", "% виручки", "N форварду", "N×курс", "N×комісія", "N×депозит"])
    for i, h in enumerate(hdr[1:]):
        ws.cell(row=1, column=2 + i, value=h)
    pj = lambda j: f"N({R}$K${16+j})"
    idj = lambda j: f"{R}$A${16+j}"
    qn = f"{d('$D$23')}*{d(PRICE)}"
    # row 3: base
    ws["A3"] = "без заходів"
    for j in range(NEV):
        ws.cell(row=3, column=2 + j, value=f"={pj(j)}")
        ws.cell(row=3, column=12 + j, value=1)
    ws["V3"] = f"={d(PAY)}"
    for c in "WXYZ":
        ws[f"{c}3"] = 0
    ws["AA3"] = 0; ws["AB3"] = 0
    # rows 4..8: single options; row 9: package; rows 12..16: package helpers
    for k in range(NOPT):
        r = 4 + k
        o = 11 + k  # row in 6_Рішення
        ws.cell(row=r, column=1, value=f"T{k+1}")
        tgt, pm, imm = f"{S}$K${o}", f"{S}$L${o}", f"{S}$M${o}"
        for j in range(NEV):
            ws.cell(row=r, column=2 + j, value=f"={pj(j)}*IF(AND({tgt}<>\"\",{tgt}={idj(j)}),N({pm}),1)")
            ws.cell(row=r, column=12 + j, value=f"=IF(AND({tgt}<>\"\",{tgt}={idj(j)}),N({imm}),1)")
        ws[f"V{r}"] = f"=IF(N({S}$F${o})>0,{S}$F${o},{d(PAY)})"
        ws[f"W{r}"] = f"=N({S}$D${o})"
        ws[f"X{r}"] = f"=N({S}$E${o})"
        ws[f"Y{r}"] = f"=N({S}$G${o})*{qn}"
        ws[f"Z{r}"] = f"=Y{r}*N({S}$H${o})"
        ws[f"AA{r}"] = f"=Y{r}*N({S}$I${o})"
        ws[f"AB{r}"] = f"=Y{r}*N({S}$J${o})"
        # package helper row (12+k): multipliers only if selected
        h = 12 + k
        fl = f"N({S}$N${o})=1"
        ws.cell(row=h, column=1, value=f"пакет: T{k+1}")
        for j in range(NEV):
            ws.cell(row=h, column=2 + j, value=f"=IF({fl},IF(AND({tgt}<>\"\",{tgt}={idj(j)}),N({pm}),1),1)")
            ws.cell(row=h, column=12 + j, value=f"=IF({fl},IF(AND({tgt}<>\"\",{tgt}={idj(j)}),N({imm}),1),1)")
        ws[f"V{h}"] = f"=IF(AND({fl},N({S}$F${o})>0),{S}$F${o},{d(PAY)})"
        for c in ("W", "X", "Y", "Z", "AA", "AB"):
            ws[f"{c}{h}"] = f"=IF({fl},{c}{r},0)"
    ws["A9"] = "пакет"
    for j in range(NEV):
        cj = COL(2 + j); cm = COL(12 + j)
        ws.cell(row=9, column=2 + j, value=f"={pj(j)}*PRODUCT({cj}12:{cj}16)")
        ws.cell(row=9, column=12 + j, value=f"=PRODUCT({cm}12:{cm}16)")
    ws["V9"] = "=MIN(V12:V16)"
    for c in ("W", "X", "Y", "Z", "AA", "AB"):
        ws[f"{c}9"] = f"=SUM({c}12:{c}16)"
    ws.sheet_state = "hidden"


def build(name, v):
    wb = Workbook()
    sheet_intro(wb, v)
    sheet_data(wb, v)
    sheet_register(wb, v)
    sheet_model(wb)
    sheet_sensitivity(wb)
    sheet_tree(wb, v)
    sheet_mc(wb, v)
    sheet_decision(wb, v)
    sheet_nbu(wb, v)
    sheet_uniforms(wb)
    sheet_calc(wb)
    wb.calculation.fullCalcOnLoad = True
    path = OUT / f"{name}.xlsx"
    wb.save(path)
    print("saved", path)


if __name__ == "__main__":
    for name, v in VERSIONS.items():
        build(name, v)
