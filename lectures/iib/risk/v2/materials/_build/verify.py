"""Independent numpy replica of the workbook engine; compares it with the values Excel saved.

Usage: uv run --with numpy --with openpyxl python verify.py
Run after finalize_excel.py. Exits with code 1 if any number differs.
"""
import sys
from pathlib import Path

import numpy as np
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_workbook as B  # noqa: E402

OUT = Path(__file__).resolve().parent.parent


def tri_inv(u, a, c, b):
    a, c, b = (np.asarray(x, float) for x in (a, c, b))
    with np.errstate(invalid="ignore", divide="ignore"):
        fc = np.where(b > a, (c - a) / np.where(b > a, b - a, 1), 0)
        lo = a + np.sqrt(u * (b - a) * (c - a))
        hi = b - np.sqrt((1 - u) * (b - a) * (b - c))
    return np.where(b > a, np.where(u < fc, lo, hi), a)


def simulate(v, sel):
    rng = np.random.default_rng(B.SEED)
    uv, uo, ui = rng.random((B.NROWS, 4)), rng.random((B.NROWS, B.NEV)), rng.random((B.NROWS, B.NEV))
    ev = list(v["events"]) + [(None,) * 15] * (B.NEV - len(v["events"]))
    p = np.array([e[8] or 0 for e in ev], float)
    a, c, b = (np.array([e[9 + k] or 0 for e in ev], float) for k in range(3))
    xl = np.array([e[12] or 0 for e in ev], float)
    ids = [e[0] for e in ev]
    S0, price = v["s0"], v["price"]
    V = v["V"]
    fx = tri_inv(uv[:, 0], *V[0]) * S0
    Q = tri_inv(uv[:, 1], *V[1])
    vcu = tri_inv(uv[:, 2], *V[2])
    vce = tri_inv(uv[:, 3], *V[3])
    imp = tri_inv(ui, a, c, b)
    PM, IM = np.ones(B.NEV), np.ones(B.NEV)
    cost = revpct = Nn = NF = NC = NCol = 0.0
    pay = v["pay"]
    for o in sel:
        _, _, _, oc, orv, opay, h, fwd, comm, coll, tgt, pm, im, _ = o
        oc, orv, h, fwd, comm, coll = (x or 0 for x in (oc, orv, h, fwd, comm, coll))
        pm = 1 if pm is None else pm; im = 1 if im is None else im
        cost += oc; revpct += orv
        if opay:
            pay = min(pay, opay)
        n = h * V[1][1] * price
        Nn += n; NF += n * fwd; NC += n * comm; NCol += n * coll
        if tgt:
            j = ids.index(tgt); PM[j] *= pm; IM[j] *= im
    occ = uo < p * PM
    loss = (occ * imp * IM).sum(1)
    xliq = (occ * xl).sum(1)
    unit = vcu + vce * fx
    wc = Q / 12 * unit * (v["cycle"] + pay) / 30 / 1e6
    profit = (Q * (price * fx - unit) / 1e6 - v["fixed"] - wc * v["rate"] - loss - cost
              - revpct * Q * price * fx / 1e6 + (NF - Nn * fx) / 1e6 - NC * S0 / 1e6)
    liq = v["cash"] + v["credit"] - wc - loss - xliq - cost - NCol * S0 / 1e6
    return profit, liq


def stats(pr, lq):
    return [pr.mean(), np.mean(pr < 0), np.percentile(pr, 5), np.percentile(pr, 1), np.percentile(lq, 5)]


bad = 0
for name in ["case-m2", "case-m3", "case-key"]:
    v = B.VERSIONS[name]
    wb = load_workbook(OUT / f"{name}.xlsx", data_only=True, read_only=True)
    ws = wb["6_Рішення"]
    opts = v["options"] or []
    variants = [("Без заходів", [])] + [(o[1], [o]) for o in opts]
    if v["flags"]:
        variants.append(("Пакет", [o for o, f in zip(opts, v["flags"]) if f]))
    print(f"\n=== {name} (курс {v['s0']})")
    for k, (lab, sel) in enumerate(variants):
        r = 20 + (k if lab != "Пакет" else B.NOPT + 1)
        xl = [ws[f"{c}{r}"].value for c in "CEFHI"]
        py = stats(*simulate(v, sel))
        diff = max(abs(float(x) - y) for x, y in zip(xl, py))
        flag = "OK" if diff < 1e-6 else "MISMATCH"
        bad += flag != "OK"
        verdict = ws[f"M{r}"].value
        print(f"{lab:38s} E={py[0]:6.2f} P(loss)={py[1]:6.1%} P5={py[2]:6.2f} P1={py[3]:7.2f} "
              f"liqP5={py[4]:6.2f} | Excel: {verdict!s:10s} {flag} (max diff {diff:.1e})")
    wm = wb["2_Модель"]; wt = wb["4_Дерево"]; ws3 = wb["3_Чутливість"]
    print("  модель: прибуток", round(wm["C19"].value, 3), "| беззбитковий курс", round(wm["C22"].value, 2),
          "| запас", f"{wm['C23'].value:.1%}", "| оборотний капітал", round(wm["C15"].value, 2))
    print("  торнадо:", [(ws3[f"B{r}"].value, round(ws3[f"C{r}"].value, 2), round(ws3[f"D{r}"].value, 2)) for r in range(14, 18)])
    print("  дерево: EV A/B/C", [round(wt[c].value, 2) for c in ("H5", "H8", "H15")], "| найкраща:", wt["C17"].value,
          "| цінність зупинки:", round(wt["C19"].value, 2))
    wr = wb["1_Реєстр"]
    print("  карта ризиків:", {wr[f"{c}{r}"].value for r in range(44, 49) for c in "CDEFG"} - {None, ""})
    wn = wb["7_Курс_НБУ"]
    print("  VaR 1м:", [round(wn[f"{c}17"].value, 2) for c in "MNO"], "| VaR 12м:", [round(wn[f"{c}24"].value, 2) for c in "MNO"],
          "| P5 1м:", [f"{wn[f'{c}14'].value:.2%}" for c in "MNO"], "| P5 12м:", [f"{wn[f'{c}22'].value:.2%}" for c in "MNO"],
          "| n:", [wn[f"{c}13"].value for c in "MNO"], [wn[f"{c}21"].value for c in "MNO"])
    wb.close()

sys.exit(1 if bad else 0)
