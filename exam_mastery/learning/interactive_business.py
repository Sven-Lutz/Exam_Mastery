"""Business models and an authored case renderer for the Interaktiv product.

Numeric models (cap table, unit economics, liquidity plan) reuse the tested lab models in ``exam_mastery/labs``
and cross-check them with exact rational arithmetic before anything is displayed. Every variant carries a
prediction question whose answer the model computes; no expected value is typed in by an author.

``authored_case`` is different on purpose: it computes nothing. It only validates and carries an author-declared
decision graph (situation, decision nodes, options with feedback, defensibility, rubric reference). Choices made by a
learner are practice, a free-text justification stays UNVERIFIED, and the self-check rubric is a learner judgement;
none of them is competence evidence (PRODUCT_CONTRACT, "Evidence levels").
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
import math
import re

from .interactive_errors import InteractionError

MONEY_MAX = 10 ** 12
SHARES_MAX = 10 ** 9


# ------------------------------------------------------------------ exact helpers and German formatting

def _exact(value, name, lo=None, hi=None, positive=False, integer=False):
    """Finite number -> Fraction (decimal literal semantics, so 0.1 stays 1/10)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InteractionError(f"{name}: finite numeric value required")
    if isinstance(value, float) and not math.isfinite(value):
        raise InteractionError(f"{name}: finite numeric value required")
    q = Fraction(value) if isinstance(value, int) else Fraction(Decimal(repr(value)))
    if integer and q.denominator != 1:
        raise InteractionError(f"{name}: whole number required")
    if positive and q <= 0:
        raise InteractionError(f"{name}: must be positive")
    if lo is not None and q < lo or hi is not None and q > hi:
        raise InteractionError(f"{name}: outside the permitted range [{lo}, {hi}]")
    return q


def de(x, digits=2):
    """German number format, round half up: 1234567.5 -> '1.234.567,50'."""
    d = (Decimal(x.numerator) / Decimal(x.denominator)) if isinstance(x, Fraction) else Decimal(repr(x))
    d = d.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    if d == 0:
        d = abs(d)
    sign = "−" if d < 0 else ""
    whole, _, frac = f"{abs(d):f}".partition(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    return sign + ".".join(groups) + ("," + frac if digits > 0 else "")


def _f(x):
    """Lab float -> Fraction of its shortest decimal representation (display only, never compared)."""
    return Fraction(Decimal(repr(float(x))))


def eur(x, digits=0):
    return de(x, digits) + " €"


def pct(x, digits=2):
    return de(100 * x, digits) + " %"


def _label(value, name, limit=40):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise InteractionError(f"{name}: short text label required (1..{limit} characters)")
    return value


def _keys(parameters, allowed, required, model):
    if not isinstance(parameters, dict):
        raise InteractionError(f"{model}: parameters must be an object")
    extra = set(parameters) - set(allowed)
    if extra:
        raise InteractionError(f"{model}: unknown parameters {sorted(extra)}")
    missing = set(required) - set(parameters)
    if missing:
        raise InteractionError(f"{model}: missing parameters {sorted(missing)}")


def _table(caption, columns, rows, highlight=None, numeric=None):
    return {"kind": "table", "caption": caption, "columns": columns, "rows": rows,
            "highlight": highlight, "numeric": numeric or list(range(1, len(columns)))}


# ------------------------------------------------------------------ cap table (reuses labs/cap_table.py)

def cap_table_trace(parameters):
    """Funding rounds, option pool, dilution and a 1x non-participating preference waterfall.

    Share counts, prices and the waterfall come from ``labs.cap_table``; ownership and prices are recomputed as
    exact fractions from the integer share counts and must agree with the lab's floats.
    """
    from ..labs import cap_table as C
    _keys(parameters, {"founders", "rounds", "exit", "ask"}, {"founders", "rounds", "exit"}, "cap_table_round")
    founders, rounds_in = parameters["founders"], parameters["rounds"]
    if not isinstance(founders, list) or not isinstance(rounds_in, list):
        raise InteractionError("cap_table_round: founders and rounds must be lists")
    for i, f in enumerate(founders):
        if not isinstance(f, dict) or set(f) != {"name", "shares"}:
            raise InteractionError(f"cap_table_round: founders[{i}] needs exactly name and shares")
        _label(f["name"], f"founders[{i}].name")
        _exact(f["shares"], f"founders[{i}].shares", hi=SHARES_MAX, positive=True, integer=True)
    for i, r in enumerate(rounds_in):
        if not isinstance(r, dict) or not set(r) <= {"name", "pre_money", "investment", "pool_pct", "pool_mode"} \
                or not {"name", "pre_money", "investment"} <= set(r):
            raise InteractionError(f"cap_table_round: rounds[{i}] needs name, pre_money, investment[, pool_pct, pool_mode]")
        _label(r["name"], f"rounds[{i}].name")
        _exact(r["pre_money"], f"rounds[{i}].pre_money", hi=MONEY_MAX, positive=True)
        _exact(r["investment"], f"rounds[{i}].investment", hi=MONEY_MAX, positive=True)
        _exact(r.get("pool_pct", 0), f"rounds[{i}].pool_pct", lo=0, hi=Fraction(49, 100))
        if r.get("pool_mode", "pre") not in ("pre", "post"):
            raise InteractionError(f"cap_table_round: rounds[{i}].pool_mode must be pre or post")
    exit_value = _exact(parameters["exit"], "exit", hi=MONEY_MAX, positive=True)
    try:
        d = C.check_data({"founders": founders, "rounds": rounds_in})
        table = C.rounds(d)
        last = table[-1]
        wf = C.waterfall(d, last, float(exit_value))
        wf_plain = C.waterfall(d, last, float(exit_value), pref=False)
    except C.CapError as exc:
        raise InteractionError(f"cap_table_round: {exc}") from exc

    names_f = [f["name"] for f in d["founders"]]
    names_r = [r["name"] for r in d["rounds"]]
    order = names_f + [C.POOL] + names_r
    ask = parameters.get("ask", {"what": "founders_pct"})
    if not isinstance(ask, dict) or ask.get("what") not in ("founders_pct", "price", "payout"):
        raise InteractionError("cap_table_round: ask.what must be founders_pct, price or payout")

    # exact cross-check of the lab's floating-point values
    founders_total = sum(f["shares"] for f in d["founders"])
    exact_prices, exact_founders = {}, [Fraction(founders_total, table[0]["total"])]
    for k, (r, row) in enumerate(zip(rounds_in, table[1:])):
        before = table[k]["total"]
        price = (_exact(r["pre_money"], "pre_money") /
                 (before + (row["new_pool"] if row["mode"] == "pre" else 0)))
        if not math.isclose(float(price), row["price"], rel_tol=1e-12):
            raise InteractionError("cap_table_round: exact price differs from the lab model")
        if sum(row["holders"].values()) != row["total"]:
            raise InteractionError("cap_table_round: share register does not add up")
        exact_prices[r["name"]] = price
        exact_founders.append(Fraction(founders_total, row["total"]))
        if not math.isclose(float(exact_founders[-1]), row["founders_pct"], rel_tol=1e-12):
            raise InteractionError("cap_table_round: exact ownership differs from the lab model")
    if not math.isclose(sum(wf["payout"].values()), float(exit_value), rel_tol=1e-9):
        raise InteractionError("cap_table_round: waterfall does not distribute the exit exactly")

    def holders_rows(row, prev=None):
        out = []
        for name in order:
            shares = row["holders"].get(name, 0)
            if not shares:
                continue
            share = Fraction(shares, row["total"])
            cells = [name, de(shares, 0), pct(share)]
            if prev is not None:
                if prev["holders"].get(name, 0):
                    change = share - Fraction(prev["holders"][name], prev["total"])
                    cells.append(("+" if change > 0 else "") + de(100 * change, 2) + " PP")
                else:
                    cells.append("neu")
            out.append(cells)
        return out

    def stack(row):
        return {"kind": "stack", "caption": "Anteile voll verwässert",
                "parts": [{"label": n, "value": float(Fraction(row["holders"][n], row["total"])),
                           "text": pct(Fraction(row["holders"][n], row["total"]), 1),
                           "role": "founder" if n in names_f else "pool" if n == C.POOL else "investor"}
                          for n in order if row["holders"].get(n)]}

    steps = [{
        "title": "Gründung: wer hält was?",
        "body": f"{len(names_f)} Gründer halten {de(founders_total, 0)} Anteile. Anteil = eigene Anteile / alle Anteile.",
        "state": {"kind": "group", "items": [
            _table("Cap Table bei Gründung", ["Gesellschafter", "Anteile", "Anteil"], holders_rows(table[0])),
            stack(table[0])]},
    }]
    for k, (r, row) in enumerate(zip(d["rounds"], table[1:])):
        before = table[k]
        price = exact_prices[r["name"]]
        pool_txt = (f"Neuer Optionspool: {pct(_exact(rounds_in[k].get('pool_pct', 0), 'p'), 0)} aller Anteile nach der Runde, "
                    + ("vor dem Geld gebildet: Die Pool-Anteile zählen zu den Anteilen vor dem Geld und senken den Preis. "
                       if row["mode"] == "pre" else
                       "nach dem Geld gebildet: Der Pool verwässert auch den neuen Investor. ")
                    + f"Neue Pool-Anteile: {de(row['new_pool'], 0)}. ") if row["new_pool"] else "Kein neuer Optionspool. "
        denom = before["total"] + (row["new_pool"] if row["mode"] == "pre" else 0)
        steps.append({
            "title": f"Runde {r['name']}: Preis, neue Anteile, Verwässerung",
            "body": (f"Post-Money = {eur(_exact(rounds_in[k]['pre_money'], 'p'))} + "
                     f"{eur(_exact(rounds_in[k]['investment'], 'i'))} = {eur(_exact(rounds_in[k]['pre_money'], 'p') + _exact(rounds_in[k]['investment'], 'i'))}. "
                     + pool_txt +
                     f"Preis je Anteil = {eur(_exact(rounds_in[k]['pre_money'], 'p'))} / {de(denom, 0)} = {eur(price, 4)}. "
                     f"Neue Investorenanteile = Investment / Preis = {de(row['inv_shares'], 0)} (ganzzahlig gerundet). "
                     f"Gründer zusammen: {pct(exact_founders[k])} → {pct(exact_founders[k + 1])}; "
                     f"ihre Anteilszahl bleibt {de(founders_total, 0)}, nur die Gesamtzahl wächst auf {de(row['total'], 0)}."),
            "state": {"kind": "group", "items": [
                _table(f"Cap Table nach {r['name']}", ["Gesellschafter", "Anteile", "Anteil", "Änderung"],
                       holders_rows(row, before)),
                stack(row)]},
        })
    inv = {r["name"]: _exact(rounds_in[i]["investment"], "i") for i, r in enumerate(d["rounds"])}
    total_last = last["total"]
    decision_rows = []
    for n in names_r:
        convert = wf_plain["payout"][n]
        took = n in wf["pref_taken"]
        decision_rows.append([n, eur(inv[n]), eur(_f(convert)), "Präferenz" if took else "Wandlung"])
    payout_rows = [[n, eur(_f(wf["payout"][n])), eur(_f(wf_plain["payout"][n]))]
                   for n in order if n in last["holders"] and last["holders"][n]]
    steps.append({
        "title": f"Exit zu {eur(exit_value)}: Präferenz oder Wandlung?",
        "body": ("1x nicht-partizipierende Präferenz, alle Runden gleichrangig: Jeder Investor erhält das Höhere aus "
                 "seinem Investment und seinem Pro-rata-Anteil am Erlös. "
                 + (f"Hier nehmen die Präferenz: {', '.join(wf['pref_taken'])}. Der Rest wird unter den übrigen Anteilen pro rata verteilt."
                    if wf["pref_taken"] else "Hier wandeln alle Investoren: Der Pro-rata-Anteil ist mehr wert als das Investment.")),
        "state": {"kind": "group", "items": [
            _table("Entscheidung je Investor", ["Investor", "Investment", "Wert bei Wandlung", "Wahl"], decision_rows,
                   numeric=[1, 2]),
            _table("Auszahlung", ["Gesellschafter", "mit Präferenz", "ohne Präferenz"], payout_rows)]},
    })

    what = ask["what"]
    if what == "founders_pct":
        if set(ask) != {"what"}:
            raise InteractionError("cap_table_round: ask founders_pct takes no further fields")
        exact = 100 * exact_founders[-1]
        question = (f"Welchen Anteil (in %) halten alle Gründer zusammen nach der Runde {names_r[-1]}? "
                    "Eine Nachkommastelle genügt.")
        result, label, tol, shown = float(exact), f"Gründeranteil nach {names_r[-1]} (in %)", 0.05, pct(exact_founders[-1])
    elif what == "price":
        name = ask.get("round")
        if set(ask) != {"what", "round"} or name not in exact_prices:
            raise InteractionError("cap_table_round: ask price needs round = name of a funding round")
        exact = exact_prices[name]
        question = f"Wie hoch ist der Preis je Anteil (in €) in der Runde {name}? Auf Cent genau."
        result, label, tol, shown = float(exact), f"Preis je Anteil in {name} (in €)", 0.005, eur(exact, 4)
    else:
        name = ask.get("holder")
        if set(ask) != {"what", "holder"} or name not in last["holders"]:
            raise InteractionError("cap_table_round: ask payout needs holder = a founder, the pool or a round")
        value = wf["payout"][name]
        question = (f"Exit zu {eur(exit_value)} mit 1x nicht-partizipierender Präferenz: Wie viel erhält {name} "
                    "(in €, auf ganze Euro)?")
        result, label, tol = value, f"Auszahlung an {name} (in €)", max(1.0, 0.0005 * value)
        shown = eur(_f(value), 2)
    return {
        "model": "cap_table_round", "question": question,
        "result": result, "result_label": label, "result_display": shown, "tolerance": tol,
        "invariant": ("Verwässerung ändert nie die eigene Anteilszahl, nur die Gesamtzahl. Ein Pool vor dem Geld "
                      "verwässert nur die Altgesellschafter; die Präferenz zählt nur, wenn der Pro-rata-Anteil "
                      "unter dem Investment liegt."),
        "steps": steps,
        "reference": "labs/cap_table.py (rounds, waterfall); exakte Bruchrechnung als Gegenprobe",
    }


# ------------------------------------------------------------------ unit economics

UE_ASK = ("margin", "ltv", "ltv_cac", "payback", "break_even")


def unit_economics_trace(parameters):
    """Subscription unit economics per customer and month; margin-based, undiscounted LTV."""
    _keys(parameters, {"price", "variable_cost", "cac", "churn", "lifetime_months", "fixed_costs", "ask"},
          {"price", "variable_cost", "cac", "fixed_costs"}, "unit_economics")
    price = _exact(parameters["price"], "price", hi=MONEY_MAX, positive=True)
    var = _exact(parameters["variable_cost"], "variable_cost", lo=0, hi=MONEY_MAX)
    cac = _exact(parameters["cac"], "cac", hi=MONEY_MAX, positive=True)
    fixed = _exact(parameters["fixed_costs"], "fixed_costs", lo=0, hi=MONEY_MAX)
    if ("churn" in parameters) == ("lifetime_months" in parameters):
        raise InteractionError("unit_economics: give exactly one of churn (monthly) or lifetime_months")
    if "churn" in parameters:
        churn = _exact(parameters["churn"], "churn", hi=1)
        if churn <= 0:
            raise InteractionError("unit_economics: churn 0 means an infinite customer lifetime; refused")
        life = 1 / churn
        life_txt = f"Lebensdauer L = 1 / Churn = 1 / {de(churn, 4)} = {de(life, 2)} Monate (geometrische Verweildauer)."
    else:
        life = _exact(parameters["lifetime_months"], "lifetime_months", hi=600, positive=True)
        churn = 1 / life
        life_txt = f"Lebensdauer L = {de(life, 2)} Monate (vorgegeben; entspricht Churn {pct(churn)} je Monat)."
    ask = parameters.get("ask", "ltv_cac")
    if ask not in UE_ASK:
        raise InteractionError(f"unit_economics: ask must be one of {', '.join(UE_ASK)}")
    margin = price - var
    ltv = margin * life
    flags = []
    if margin <= 0:
        flags.append("Warnung: Deckungsbeitrag ≤ 0 – jeder zusätzliche Kunde vergrößert den Verlust; "
                     "Payback und Break-even existieren nicht.")
        if ask in ("ltv_cac", "payback", "break_even"):
            raise InteractionError(f"unit_economics: {ask} is undefined for a non-positive contribution margin")
    ratio = ltv / cac
    payback = cac / margin if margin > 0 else None
    be_exact = fixed / margin if margin > 0 else None
    be = math.ceil(be_exact) if be_exact is not None else None
    if ratio < 1 and margin > 0:
        flags.append("Warnung: LTV/CAC < 1 – die Akquisition kostet mehr, als der Kunde je beiträgt.")
    if payback is not None and payback > life:
        flags.append("Warnung: Die Amortisationszeit der Akquisition übersteigt die erwartete Lebensdauer.")
    metrics = [["Deckungsbeitrag je Kunde und Monat", eur(margin, 2)], ["Lebensdauer (Monate)", de(life, 2)],
               ["LTV (deckungsbeitragsbasiert)", eur(ltv, 2)], ["LTV / CAC", de(ratio, 2)],
               ["CAC-Payback (Monate)", de(payback, 2) if payback is not None else "–"],
               ["Break-even (aktive Kunden)", de(be, 0) if be is not None else "–"]]

    def table(upto, hi):
        return _table("Kennzahlen", ["Größe", "Wert"], metrics[:upto], highlight=hi)

    steps = [
        {"title": "1 · Deckungsbeitrag je Kunde", "state": table(1, 0),
         "body": f"DB = Preis − variable Kosten = {eur(price, 2)} − {eur(var, 2)} = {eur(margin, 2)} je Kunde und Monat. "
                 "Nur der Deckungsbeitrag, nicht der Umsatz, kann Akquisition und Fixkosten bezahlen."
                 + (" " + flags[0] if margin <= 0 else "")},
        {"title": "2 · Erwartete Kundenlebensdauer", "state": table(2, 1), "body": life_txt},
        {"title": "3 · Lifetime Value und LTV/CAC", "state": table(4, 3),
         "body": f"LTV = DB · L = {eur(margin, 2)} · {de(life, 2)} = {eur(ltv, 2)} (ohne Diskontierung). "
                 f"LTV / CAC = {eur(ltv, 2)} / {eur(cac, 2)} = {de(ratio, 2)}."},
        {"title": "4 · Amortisation der Akquisitionskosten", "state": table(5, 4),
         "body": (f"Payback = CAC / DB = {eur(cac, 2)} / {eur(margin, 2)} = {de(payback, 2)} Monate."
                  if payback is not None else "Bei DB ≤ 0 wird der CAC nie zurückverdient.")},
        {"title": "5 · Break-even der Fixkosten", "state": table(6, 5),
         "body": (f"Benötigte aktive Kunden = Fixkosten / DB = {eur(fixed, 2)} / {eur(margin, 2)} = {de(be_exact, 2)}, "
                  f"aufgerundet {de(be, 0)} Kunden (ohne die Akquisitionskosten)." if be is not None
                  else "Ohne positiven Deckungsbeitrag deckt keine Kundenzahl die Fixkosten.")
                 + ("" if not flags else " " + " ".join(f for f in flags if not f.startswith("Warnung: Deckungsbeitrag")))},
    ]
    spec = {
        "margin": (margin, "Deckungsbeitrag je Kunde und Monat (in €)", 0.005, eur(margin, 2),
                   "Wie hoch ist der Deckungsbeitrag je Kunde und Monat (in €)?"),
        "ltv": (ltv, "LTV (in €)", 0.5, eur(ltv, 2),
                "Wie hoch ist der deckungsbeitragsbasierte Lifetime Value eines Kunden (in €, ohne Diskontierung)?"),
        "ltv_cac": (ratio, "LTV / CAC", 0.01, de(ratio, 2) if margin > 0 else "", "Wie groß ist das Verhältnis LTV / CAC? Zwei Nachkommastellen."),
        "payback": (payback, "CAC-Payback (Monate)", 0.05, de(payback, 2) if payback else "",
                    "Nach wie vielen Monaten hat ein Kunde seine Akquisitionskosten zurückverdient? Eine Nachkommastelle."),
        "break_even": (be, "Break-even (aktive Kunden)", 0, de(be, 0) if be else "",
                       "Wie viele aktive Kunden braucht das Unternehmen mindestens, damit der Deckungsbeitrag die "
                       "monatlichen Fixkosten deckt?"),
    }[ask]
    value, label, tol, shown, question = spec
    return {
        "model": "unit_economics", "question": question, "flags": flags,
        "result": float(value), "result_label": label, "result_display": shown, "tolerance": tol,
        "invariant": "LTV = Deckungsbeitrag · Lebensdauer; Payback = CAC / Deckungsbeitrag; "
                     "Break-even = Fixkosten / Deckungsbeitrag. Alle drei brauchen einen positiven Deckungsbeitrag.",
        "steps": steps,
    }


# ------------------------------------------------------------------ liquidity plan (reuses labs/models.cashflow)

LP_ASK = ("ccc", "first_gap_month", "financing_need")


def liquidity_plan_trace(parameters):
    """Monthly cash plan: receivables collected after DSO, purchases paid after DPO, other outflows immediately."""
    from ..labs.models import cashflow
    _keys(parameters, {"opening_cash", "sales", "purchases", "other_outflows", "dso", "dio", "dpo", "ask"},
          {"opening_cash", "sales", "purchases", "other_outflows", "dso", "dio", "dpo"}, "liquidity_plan")
    opening = _exact(parameters["opening_cash"], "opening_cash", lo=-MONEY_MAX, hi=MONEY_MAX)
    lists = {}
    for key in ("sales", "purchases", "other_outflows"):
        xs = parameters[key]
        if not isinstance(xs, list) or not 1 <= len(xs) <= 24:
            raise InteractionError(f"liquidity_plan: {key} must list 1..24 monthly amounts")
        lists[key] = [_exact(x, f"{key}[{i}]", lo=0, hi=MONEY_MAX) for i, x in enumerate(xs)]
    horizon = len(lists["sales"])
    if any(len(v) != horizon for v in lists.values()):
        raise InteractionError("liquidity_plan: sales, purchases and other_outflows need the same number of months")
    days = {}
    for key in ("dso", "dio", "dpo"):
        days[key] = _exact(parameters[key], key, lo=0, hi=365, integer=True)
    for key in ("dso", "dpo"):
        if days[key] % 30 or days[key] > 180:
            raise InteractionError(f"liquidity_plan: {key} must be 0, 30, …, 180 days (whole 30-day months)")
    ask = parameters.get("ask", "first_gap_month")
    if ask not in LP_ASK:
        raise InteractionError(f"liquidity_plan: ask must be one of {', '.join(LP_ASK)}")
    lag_s, lag_p = int(days["dso"]) // 30, int(days["dpo"]) // 30
    ccc = days["dso"] + days["dio"] - days["dpo"]
    paid_purchases = [lists["purchases"][t - lag_p] if t >= lag_p else Fraction(0) for t in range(horizon)]
    lab = cashflow([float(x) for x in lists["sales"]], lag_s, [float(x) for x in paid_purchases],
                   [float(x) for x in lists["other_outflows"]], float(opening), horizon)
    # exact recomputation of the same ledger
    inflow = [lists["sales"][t - lag_s] if t >= lag_s else Fraction(0) for t in range(horizon)]
    outflow = [paid_purchases[t] + lists["other_outflows"][t] for t in range(horizon)]
    balance, running = [], opening
    for a, b in zip(inflow, outflow):
        running += a - b
        balance.append(running)
    if any(not math.isclose(float(x), y, rel_tol=1e-12, abs_tol=1e-6) for x, y in zip(balance, lab["balance"])):
        raise InteractionError("liquidity_plan: exact ledger differs from the lab model")
    gap = next((t + 1 for t, x in enumerate(balance) if x < 0), None)
    if gap != lab["first_shortfall"]:
        raise InteractionError("liquidity_plan: first shortfall differs from the lab model")
    need = max(Fraction(0), -min(balance))
    rows = []
    prev = opening
    for t in range(horizon):
        rows.append([f"Monat {t + 1}", eur(prev), eur(inflow[t]), eur(outflow[t]), eur(balance[t])])
        prev = balance[t]
    steps = [
        {"title": "1 · Cash Conversion Cycle",
         "body": f"CCC = DSO + DIO − DPO = {days['dso']} + {days['dio']} − {days['dpo']} = {ccc} Tage. So lange ist "
                 "Geld zwischen Bezahlen der Lieferanten und Eingang der Kundenzahlung gebunden.",
         "state": _table("Kennzahlen in Tagen", ["Größe", "Tage"],
                         [["DSO (Forderungslaufzeit)", str(days["dso"])], ["DIO (Lagerdauer)", str(days["dio"])],
                          ["DPO (Lieferantenziel)", str(days["dpo"])], ["CCC", str(ccc)]], highlight=3)},
        {"title": "2 · Zahlungszeitpunkte verschieben",
         "body": f"Umsätze werden nach {lag_s} Monat(en) bezahlt (DSO {days['dso']} Tage), Einkäufe nach {lag_p} Monat(en) "
                 f"(DPO {days['dpo']} Tage); sonstige Auszahlungen sofort. DIO verlängert den CCC, verschiebt hier aber "
                 "keine Zahlung: Einkäufe sind als Monatswerte vorgegeben.",
         "state": _table("Ein- und Auszahlungen", ["Monat", "Umsatz", "Einzahlung", "Einkauf", "Auszahlung"],
                         [[f"Monat {t + 1}", eur(lists["sales"][t]), eur(inflow[t]), eur(lists["purchases"][t]),
                           eur(outflow[t])] for t in range(horizon)])},
        {"title": "3 · Kontostand Monat für Monat",
         "body": f"Kontostand = Vormonat + Einzahlungen − Auszahlungen, beginnend bei {eur(opening)}. "
                 + (f"Erstmals negativ in Monat {gap}." if gap else "Der Kontostand bleibt in jedem Monat ≥ 0."),
         "state": _table("Liquiditätsplan", ["Monat", "Anfang", "Ein", "Aus", "Ende"], rows,
                         highlight=(gap - 1) if gap else None)},
        {"title": "4 · Finanzierungsbedarf",
         "body": (f"Tiefster Kontostand {eur(min(balance))} in Monat {lab['min_period']}; Finanzierungsbedarf "
                  f"{eur(need)}. " if need else "Kein Finanzierungsbedarf im Planungszeitraum. ")
                 + (f"Am Ende stehen noch {eur(lab['unpaid_orders'])} Forderungen aus." if lab["unpaid_orders"] else ""),
         "state": {"kind": "bars", "caption": "Kontostand am Monatsende",
                   "bars": [{"label": f"M{t + 1}", "value": float(x), "text": eur(x)} for t, x in enumerate(balance)],
                   "highlight": (gap - 1) if gap else None}},
    ]
    if lag_s:
        alt = cashflow([float(x) for x in lists["sales"]], lag_s - 1, [float(x) for x in paid_purchases],
                       [float(x) for x in lists["other_outflows"]], float(opening), horizon)
        steps[3]["body"] += (f" Gegenprobe: Mit 30 Tagen kürzerem DSO läge der Finanzierungsbedarf bei "
                             f"{eur(_f(alt['financing_need']))}.")
    spec = {
        "ccc": (ccc, "Cash Conversion Cycle (Tage)", 0, f"{ccc} Tage",
                "Wie viele Tage beträgt der Cash Conversion Cycle?"),
        "first_gap_month": (gap or 0, "erster Monat mit negativem Kontostand (0 = keiner)", 0,
                            f"Monat {gap}" if gap else "keiner (0)",
                            "In welchem Monat wird der Kontostand erstmals negativ? Gib 0 ein, wenn er nie negativ wird."),
        "financing_need": (need, "Finanzierungsbedarf (in €)", 0.5, eur(need),
                           "Wie hoch ist der Finanzierungsbedarf (in €), also der Betrag, um den der Kontostand an "
                           "seinem Tiefpunkt unter null liegt?"),
    }[ask]
    value, label, tol, shown, question = spec
    return {
        "model": "liquidity_plan", "question": question,
        "result": float(value), "result_label": label, "result_display": shown, "tolerance": tol,
        "invariant": "Kontostand_t = Kontostand_(t−1) + Einzahlungen_t − Auszahlungen_t. Gewinn ist nicht Liquidität: "
                     "Ein längeres Zahlungsziel der Kunden verschiebt Einzahlungen, nicht Auszahlungen.",
        "steps": steps,
        "reference": "labs/models.py cashflow(); exakte Bruchrechnung als Gegenprobe",
    }


# ------------------------------------------------------------------ authored case / scenario decision

CASE_ID = re.compile(r"^[a-z][a-z0-9_-]{0,40}$")
DEFENSIBILITY = ("best", "defensible", "weak")
CASE_TYPES = ("case_reasoning", "scenario_decision")


def _text(value, name, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise InteractionError(f"authored_case: {name} requires 1..{limit} characters of text")
    return value


def authored_case(parameters, context=None):
    """Validate one authored decision graph. No feedback or rating is generated here.

    context (optional): {"competency_ids": set, "misconception_ids": set} of the learning unit; option links must
    resolve inside it.
    """
    allowed = {"situation", "start", "nodes", "justification_prompt", "rubric"}
    _keys(parameters, allowed, allowed, "authored_case")
    situation = _text(parameters["situation"], "situation", 3000)
    rubric = parameters["rubric"]
    if not isinstance(rubric, list) or not 1 <= len(rubric) <= 8:
        raise InteractionError("authored_case: rubric needs 1..8 criteria")
    rubric_ids = []
    for i, item in enumerate(rubric):
        if not isinstance(item, dict) or set(item) != {"id", "criterion"} or not isinstance(item["id"], str) \
                or not CASE_ID.fullmatch(item["id"]):
            raise InteractionError(f"authored_case: rubric[{i}] needs id and criterion")
        _text(item["criterion"], f"rubric[{i}].criterion", 300)
        rubric_ids.append(item["id"])
    if len(set(rubric_ids)) != len(rubric_ids):
        raise InteractionError("authored_case: duplicate rubric id")
    nodes = parameters["nodes"]
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 12:
        raise InteractionError("authored_case: 1..12 decision nodes required")
    by_id = {}
    for i, node in enumerate(nodes):
        if not isinstance(node, dict) or set(node) != {"id", "prompt", "options"}:
            raise InteractionError(f"authored_case: nodes[{i}] needs exactly id, prompt, options")
        if not isinstance(node["id"], str) or not CASE_ID.fullmatch(node["id"]) or node["id"] in by_id:
            raise InteractionError(f"authored_case: nodes[{i}] has an invalid or duplicate id")
        by_id[node["id"]] = node
    ctx = context or {}
    for node in nodes:
        where = f"node {node['id']}"
        _text(node["prompt"], f"{where}.prompt", 600)
        options = node["options"]
        if not isinstance(options, list) or not 2 <= len(options) <= 6:
            raise InteractionError(f"authored_case: {where} needs 2..6 options")
        seen = set()
        for j, opt in enumerate(options):
            keys = {"id", "label", "feedback", "defensibility", "next", "rubric_ref", "competency_ids", "misconception_ids"}
            if not isinstance(opt, dict) or not set(opt) <= keys or \
                    not {"id", "label", "feedback", "defensibility", "next", "rubric_ref"} <= set(opt):
                raise InteractionError(f"authored_case: {where} option {j} needs id, label, feedback, defensibility, "
                                       "next, rubric_ref")
            if not isinstance(opt["id"], str) or not CASE_ID.fullmatch(opt["id"]) or opt["id"] in seen:
                raise InteractionError(f"authored_case: {where} option {j} has an invalid or duplicate id")
            seen.add(opt["id"])
            _text(opt["label"], f"{where}.{opt['id']}.label", 300)
            _text(opt["feedback"], f"{where}.{opt['id']}.feedback", 1200)
            if opt["defensibility"] not in DEFENSIBILITY:
                raise InteractionError(f"authored_case: {where}.{opt['id']}: defensibility must be best, defensible or weak")
            if opt["next"] is not None and opt["next"] not in by_id:
                raise InteractionError(f"authored_case: {where}.{opt['id']}: dangling next {opt['next']!r}")
            if opt["rubric_ref"] not in rubric_ids:
                raise InteractionError(f"authored_case: {where}.{opt['id']}: unknown rubric_ref {opt['rubric_ref']!r}")
            for field, known in (("competency_ids", ctx.get("competency_ids")),
                                 ("misconception_ids", ctx.get("misconception_ids"))):
                refs = opt.get(field, [])
                if not isinstance(refs, list) or not all(isinstance(x, str) for x in refs) or len(set(refs)) != len(refs):
                    raise InteractionError(f"authored_case: {where}.{opt['id']}.{field} must be a list of unique IDs")
                if known is not None and set(refs) - set(known):
                    raise InteractionError(f"authored_case: {where}.{opt['id']}.{field}: unknown "
                                           f"{sorted(set(refs) - set(known))}")
    start = parameters["start"]
    if start not in by_id:
        raise InteractionError("authored_case: start must name a decision node")
    # acyclic, everything reachable, and at least one path from start to an end using only best/defensible options
    state, order = {}, []

    def visit(nid):
        if state.get(nid) == 1:
            raise InteractionError(f"authored_case: cycle through node {nid}")
        if state.get(nid) == 2:
            return
        state[nid] = 1
        for opt in by_id[nid]["options"]:
            if opt["next"] is not None:
                visit(opt["next"])
        state[nid] = 2
        order.append(nid)
    visit(start)
    unreachable = sorted(set(by_id) - set(state))
    if unreachable:
        raise InteractionError(f"authored_case: unreachable nodes {unreachable}")
    good = {}
    for nid in order:   # reverse topological order: successors first
        good[nid] = any(o["defensibility"] != "weak" and (o["next"] is None or good[o["next"]])
                        for o in by_id[nid]["options"])
    if not good[start]:
        raise InteractionError("authored_case: no path from start to an end consists of best/defensible options")
    if not any(o["defensibility"] == "best" for n in nodes for o in n["options"]):
        raise InteractionError("authored_case: at least one option must be marked best")
    return {
        "model": "authored_case", "situation": situation, "start": start, "nodes": nodes, "rubric": rubric,
        "justification_prompt": _text(parameters["justification_prompt"], "justification_prompt", 600),
        "assessment_scope": "autorendeklarierte Rückmeldung; Entscheidungen sind Übung, die Begründung bleibt "
                            "unbewertet (UNVERIFIED)",
    }


MODELS = {
    "cap_table_round": cap_table_trace,
    "unit_economics": unit_economics_trace,
    "liquidity_plan": liquidity_plan_trace,
}
