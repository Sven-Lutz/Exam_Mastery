"""Business interactive models (cap table, unit economics, liquidity plan) and authored cases for Interaktiv.

Synthetic data only. Expected values are recomputed independently here (exact fractions or the lab models),
never copied from the renderer. No network, no model calls.
"""
import copy
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

from exam_mastery.labs import cap_table as C
from exam_mastery.labs.models import cashflow
from exam_mastery.learning import experience as ex
from exam_mastery.learning import interactive_business as ib
from exam_mastery.learning import interactive_reference as ir
from exam_mastery.learning.experience_evidence import (EvidenceError, SCHEMA, assessment_revision, summarize)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "experience_business_reference.json"
FOUNDERS = [{"name": "Gründerin A", "shares": 600000}, {"name": "Gründer B", "shares": 400000}]
ROUNDS = [{"name": "Seed", "pre_money": 4000000, "investment": 1000000, "pool_pct": 0.1, "pool_mode": "pre"},
          {"name": "Serie A", "pre_money": 12000000, "investment": 4000000, "pool_pct": 0.05, "pool_mode": "pre"}]


def unit():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def cap(**over):
    p = {"founders": copy.deepcopy(FOUNDERS), "rounds": copy.deepcopy(ROUNDS), "exit": 60000000}
    p.update(over)
    return p


# ------------------------------------------------------------------ cap table

def test_cap_table_reuses_lab_and_is_exact():
    t = ib.cap_table_trace(cap())
    table = C.rounds(C.check_data({"founders": FOUNDERS, "rounds": ROUNDS}))
    assert t["result"] == pytest.approx(100 * table[-1]["founders_pct"], abs=1e-12)
    assert Fraction(t["result"]).limit_denominator(10 ** 9) == Fraction(100 * 1000000, table[-1]["total"])
    assert t["result_display"] == "49,00 %"
    assert "Serie A" in t["question"] and "%" in t["question"]
    assert [s["title"].split(":")[0] for s in t["steps"]] == [
        "Gründung", "Runde Seed", "Runde Serie A", "Exit zu 60.000.000 €"]
    assert t["tolerance"] == 0.05


def test_cap_table_price_and_pool_timing():
    pre = ib.cap_table_trace(cap(ask={"what": "price", "round": "Seed"}))
    # independent: pool before the money is part of the pre-money share count
    pool = round(0.1 * 1000000 * 1.25 / (1 - 0.125))
    assert pre["result"] == pytest.approx(4000000 / (1000000 + pool))
    rounds = copy.deepcopy(ROUNDS)
    rounds[0]["pool_mode"] = "post"
    post = ib.cap_table_trace(cap(rounds=rounds, ask={"what": "price", "round": "Seed"}))
    assert post["result"] == pytest.approx(4.0)   # pre-money / existing shares
    only_seed_post = ib.cap_table_trace(cap(rounds=rounds[:1]))
    only_seed_pre = ib.cap_table_trace(cap(rounds=ROUNDS[:1]))
    assert only_seed_post["result"] > only_seed_pre["result"]   # a post-money pool also dilutes the investor
    assert only_seed_pre["result"] == pytest.approx(70.0, abs=0.001)


def test_cap_table_waterfall_preference_decision_at_low_exit():
    t = ib.cap_table_trace(cap(exit=7500000, ask={"what": "payout", "holder": "Gründerin A"}))
    d = C.check_data({"founders": FOUNDERS, "rounds": ROUNDS})
    last = C.rounds(d)[-1]
    w = C.waterfall(d, last, 7500000)
    plain = C.waterfall(d, last, 7500000, pref=False)
    assert w["pref_taken"], "the fixture's low exit must make at least one investor take the preference"
    assert t["result"] == pytest.approx(w["payout"]["Gründerin A"])
    assert t["result"] < plain["payout"]["Gründerin A"]
    assert math.isclose(sum(w["payout"].values()), 7500000)
    exit_step = t["steps"][-1]
    assert "Präferenz" in exit_step["body"]
    decisions = exit_step["state"]["items"][0]["rows"]
    assert {r[0]: r[3] for r in decisions}["Serie A"] in ("Präferenz", "Wandlung")
    assert [r[3] for r in decisions].count("Präferenz") == len(w["pref_taken"])


def test_fixture_case_numbers_are_backed_by_the_model():
    """The authored term-sheet case quotes 80 % and 63,3 %; both must follow from the cap-table model."""
    a = ib.cap_table_trace(cap(rounds=[{"name": "A", "pre_money": 4000000, "investment": 1000000}], exit=1))
    b = ib.cap_table_trace(cap(rounds=[{"name": "B", "pre_money": 5000000, "investment": 1000000,
                                         "pool_pct": 0.2, "pool_mode": "pre"}], exit=1))
    assert a["result_display"] == "80,00 %"
    assert round(b["result"], 1) == 63.3
    text = json.dumps(unit(), ensure_ascii=False)
    assert "etwa 63,3 %, bei A 80 %" in text


@pytest.mark.parametrize("over", [
    {"founders": [{"name": "A", "shares": 0}]},
    {"founders": [{"name": "A", "shares": 1.5}]},
    {"founders": [{"name": "A", "shares": True}]},
    {"rounds": []},
    {"rounds": ROUNDS * 3},
    {"rounds": [{**ROUNDS[0], "pool_pct": 0.6}]},
    {"rounds": [{**ROUNDS[0], "pool_mode": "later"}]},
    {"rounds": [{**ROUNDS[0], "pre_money": float("nan")}]},
    {"rounds": [{**ROUNDS[0], "name": "Gründerin A"}]},
    {"exit": 0},
    {"exit": -5},
    {"ask": {"what": "irr"}},
    {"ask": {"what": "price", "round": "Serie Z"}},
    {"ask": {"what": "payout", "holder": "Fremder"}},
    {"ask": {"what": "founders_pct", "extra": 1}},
    {"bonus": 1},
])
def test_cap_table_fail_closed(over):
    with pytest.raises(ir.InteractionError):
        ib.cap_table_trace(cap(**over))


# ------------------------------------------------------------------ unit economics

UE = {"price": 49, "variable_cost": 9, "cac": 480, "churn": 0.04, "fixed_costs": 30000}


@pytest.mark.parametrize("ask,expected", [
    ("margin", Fraction(40)), ("ltv", Fraction(1000)), ("ltv_cac", Fraction(1000, 480)),
    ("payback", Fraction(12)), ("break_even", Fraction(750)),
])
def test_unit_economics_exact(ask, expected):
    t = ib.unit_economics_trace({**UE, "ask": ask})
    assert t["result"] == float(expected)
    assert t["flags"] == []
    assert t["question"].endswith("?") or t["question"].endswith(".")


def test_unit_economics_lifetime_break_even_rounds_up_and_flags():
    t = ib.unit_economics_trace({"price": 30, "variable_cost": 7, "cac": 900, "lifetime_months": 20,
                                 "fixed_costs": 10000, "ask": "break_even"})
    assert t["result"] == math.ceil(10000 / 23) == 435
    flags = ib.unit_economics_trace({"price": 30, "variable_cost": 7, "cac": 900, "lifetime_months": 20,
                                     "fixed_costs": 10000, "ask": "ltv_cac"})["flags"]
    assert any("LTV/CAC < 1" in f for f in flags)
    assert any("Lebensdauer" in f for f in flags)   # payback 39 months > 20 months lifetime


def test_unit_economics_negative_margin_flagged_and_undefined_metrics_refused():
    t = ib.unit_economics_trace({"price": 20, "variable_cost": 24, "cac": 100, "lifetime_months": 12,
                                 "fixed_costs": 1000, "ask": "ltv"})
    assert t["result"] == -48
    assert t["result_display"] == "−48,00 €"
    assert any("Deckungsbeitrag ≤ 0" in f for f in t["flags"])
    for ask in ("payback", "break_even", "ltv_cac"):
        with pytest.raises(ir.InteractionError, match="non-positive contribution margin"):
            ib.unit_economics_trace({"price": 20, "variable_cost": 24, "cac": 100, "lifetime_months": 12,
                                     "fixed_costs": 1000, "ask": ask})


@pytest.mark.parametrize("params", [
    {**UE, "churn": 0},
    {**UE, "churn": 1.2},
    {**UE, "lifetime_months": 10},                       # churn and lifetime together
    {k: v for k, v in UE.items() if k != "churn"},       # neither
    {**UE, "cac": 0},
    {**UE, "price": "49"},
    {**UE, "ask": "npv"},
    {**UE, "variable_cost": -1},
])
def test_unit_economics_fail_closed(params):
    with pytest.raises(ir.InteractionError):
        ib.unit_economics_trace(params)


# ------------------------------------------------------------------ liquidity plan

LP = {"opening_cash": 50000, "sales": [20000, 30000, 40000, 50000, 60000, 60000],
      "purchases": [15000, 20000, 25000, 30000, 30000, 30000], "other_outflows": [20000] * 6,
      "dso": 60, "dio": 30, "dpo": 30}


def brute_balance(p):
    lag_s, lag_p, bal, out = p["dso"] // 30, p["dpo"] // 30, Fraction(p["opening_cash"]), []
    for t in range(len(p["sales"])):
        bal += (p["sales"][t - lag_s] if t >= lag_s else 0) - (p["purchases"][t - lag_p] if t >= lag_p else 0) \
            - p["other_outflows"][t]
        out.append(bal)
    return out


def test_liquidity_plan_matches_independent_ledger_and_lab():
    bal = brute_balance(LP)
    gap = next(t + 1 for t, b in enumerate(bal) if b < 0)
    assert ib.liquidity_plan_trace({**LP, "ask": "first_gap_month"})["result"] == gap == 2
    need = ib.liquidity_plan_trace({**LP, "ask": "financing_need"})
    assert need["result"] == float(-min(bal)) == 50000
    shifted = [0] + LP["purchases"][:-1]
    assert cashflow(LP["sales"], 2, shifted, LP["other_outflows"], 50000)["financing_need"] == 50000
    ccc = ib.liquidity_plan_trace({**LP, "ask": "ccc"})
    assert ccc["result"] == 60 and ccc["result_display"] == "60 Tage"
    table = need["steps"][2]["state"]
    assert table["highlight"] == 1 and table["rows"][1][-1].startswith("−")
    assert len(need["steps"][3]["state"]["bars"]) == 6


def test_liquidity_plan_without_gap_and_dso_counterfactual():
    rich = {**LP, "opening_cash": 200000}
    t = ib.liquidity_plan_trace({**rich, "ask": "first_gap_month"})
    assert t["result"] == 0 and t["result_display"] == "keiner (0)"
    assert "Gegenprobe" in ib.liquidity_plan_trace(LP)["steps"][3]["body"]


@pytest.mark.parametrize("params", [
    {**LP, "dso": 45},
    {**LP, "dpo": 210},
    {**LP, "dio": -1},
    {**LP, "sales": LP["sales"][:3]},
    {**LP, "sales": []},
    {**LP, "purchases": [-1] * 6},
    {**LP, "ask": "irr"},
    {k: v for k, v in LP.items() if k != "dio"},
])
def test_liquidity_plan_fail_closed(params):
    with pytest.raises(ir.InteractionError):
        ib.liquidity_plan_trace(params)


def test_german_number_format():
    assert ib.de(Fraction(1234567, 2), 2) == "617.283,50"
    assert ib.de(Fraction(-1, 3), 2) == "−0,33"
    assert ib.de(Fraction(-1, 1000), 2) == "0,00"
    assert ib.eur(1000000) == "1.000.000 €"
    assert ib.pct(Fraction(7, 10), 1) == "70,0 %"


# ------------------------------------------------------------------ authored case

def case_interaction():
    return copy.deepcopy(next(i for i in unit()["interactions"] if i["id"] == "interaction/term-sheet-case"))


def test_authored_case_compiles_without_generated_feedback():
    u = unit()
    spec = ir.build_interaction(case_interaction(), u)
    v = spec["variants"][0]
    assert v["model"] == "authored_case" and v["start"] == "first-look"
    assert "result" not in v
    authored = {o["feedback"] for n in case_interaction()["variants"][0]["parameters"]["nodes"] for o in n["options"]}
    assert {o["feedback"] for n in v["nodes"] for o in n["options"]} == authored


def _mutate(fn):
    i = case_interaction()
    fn(i["variants"][0]["parameters"])
    return i


@pytest.mark.parametrize("mutation,message", [
    (lambda p: p["nodes"][0]["options"][0].update(next="nowhere"), "dangling"),
    (lambda p: p["nodes"][2]["options"][0].update(next="first-look"), "cycle"),
    (lambda p: p["nodes"][0]["options"][0].update(feedback=" "), "feedback"),
    (lambda p: p["nodes"][0]["options"][0].pop("feedback"), "feedback"),
    (lambda p: p["nodes"][1]["options"][0].update(defensibility="great"), "defensibility"),
    (lambda p: p["nodes"][1]["options"][0].update(rubric_ref="missing"), "rubric_ref"),
    (lambda p: [o.update(defensibility="weak") for o in p["nodes"][2]["options"]], "no path"),
    (lambda p: p["nodes"].append({"id": "orphan", "prompt": "?", "options": p["nodes"][2]["options"]}), "unreachable"),
    (lambda p: p.update(start="missing"), "start"),
    (lambda p: p["nodes"][0]["options"].__delitem__(slice(1, None)), "2..6 options"),
    (lambda p: p["nodes"][0]["options"][0].update(misconception_ids=["ent/unknown"]), "unknown"),
    (lambda p: p["nodes"][0]["options"][1].update(competency_ids=["ent/unknown"]), "unknown"),
    (lambda p: p.update(rubric=[]), "rubric"),
    (lambda p: p.update(extra="x"), "unknown parameters"),
])
def test_authored_case_validation_is_strict(mutation, message):
    with pytest.raises(ir.InteractionError, match=message):
        ir.build_interaction(_mutate(mutation), unit())


def test_case_types_and_model_must_match():
    i = case_interaction()
    i["type"] = "explorable_model"
    with pytest.raises(ir.InteractionError, match="authored_case"):
        ir.build_interaction(i)
    j = copy.deepcopy(next(x for x in unit()["interactions"] if x["id"] == "interaction/unit-economics"))
    j["type"] = "case_reasoning"
    with pytest.raises(ir.InteractionError, match="authored_case"):
        ir.build_interaction(j)


# ------------------------------------------------------------------ fixture, rendering and evidence

def test_fixture_validates_renders_and_publishes(tmp_path):
    u = unit()
    assert u["source_mode"] == "synthetic"
    assert ex.validate(u)["valid"], ex.validate(u)["errors"]
    page = ir.render_html(u)
    assert "window.EMI" in page and "case-lab" in page and "variant-question" in page
    assert page.count('class="experience case-lab"') == 2
    assert "@media (prefers-color-scheme:dark)" in page
    assert ir.publish(u, tmp_path)["status"] == "CREATED_OR_UPDATED"


def test_case_text_cannot_inject_html():
    u = unit()
    p = next(i for i in u["interactions"] if i["id"] == "interaction/term-sheet-case")["variants"][0]["parameters"]
    p["situation"] = "</script><script>alert(7)</script>"
    p["justification_prompt"] = "<img src=x onerror=alert(8)>"
    page = ir.render_html(u)
    assert "<script>alert(7)" not in page and "<img src=x" not in page
    assert "&lt;img src=x onerror=alert(8)&gt;" in page


def _log(u, events):
    return {"schema": SCHEMA, "unit_id": u["unit_id"], "assessment_revision": assessment_revision(u), "events": events}


def _choice(node, option, at="2026-11-30T10:00:00Z", iid="interaction/term-sheet-case", variant=0):
    return {"type": "case_choice", "interaction_id": iid, "variant": variant, "node_id": node, "option_id": option, "at": at}


def test_case_events_are_practice_and_justification_unverified():
    u = unit()
    events = [_choice("first-look", "headline"), _choice("pool-effect", "prefer-a"), _choice("exit-check", "low-exit"),
              {"type": "case_justification", "interaction_id": "interaction/term-sheet-case", "variant": 0,
               "response_chars": 120, "at": "2026-11-30T10:05:00Z"},
              {"type": "attempt", "task_id": "task/ltv", "response_chars": 4, "at": "2026-11-30T10:06:00Z"}]
    s = summarize(_log(u, events), u)
    case = s["cases"]["interaction/term-sheet-case"]
    assert case == {"choices": 3, "paths_completed": 1, "justifications": 1,
                    "status": "JUSTIFICATION_UNVERIFIED", "evidence": "PRACTICE_ONLY"}
    assert s["cases"]["interaction/cash-scenario"]["status"] == "NOT_STARTED"
    assert s["correctness"] == s["mastery"] == "NOT_EVALUATED"
    assert s["assessments"]["task/ltv"]["status"] == "ATTEMPTED_UNVERIFIED"
    assert s["assessments"]["task/case-memo"]["status"] == "NOT_ATTEMPTED"   # case work is no assessment attempt
    from exam_mastery.learning.experience_adaptation import recommend
    assert recommend(u, _log(u, events))   # case events never reach the task policy


@pytest.mark.parametrize("events,message", [
    ([_choice("pool-effect", "prefer-a")], "not on the current case path"),
    ([_choice("first-look", "nonsense")], "unknown case node or option"),
    ([_choice("first-look", "headline", iid="interaction/cap-table")], "unknown authored case"),
    ([_choice("first-look", "headline", variant=3)], "unknown case variant"),
    ([_choice("first-look", "headline"),
      {"type": "case_justification", "interaction_id": "interaction/term-sheet-case", "variant": 0,
       "response_chars": 9, "at": "2026-11-30T10:01:00Z"}], "before the case path is complete"),
    ([{**_choice("first-look", "headline"), "text": "my answer"}], "unknown or missing fields"),
])
def test_case_event_audit_fails_closed(events, message):
    u = unit()
    with pytest.raises(EvidenceError, match=message):
        summarize(_log(u, events), u)


def test_revision_binds_case_content_only_for_units_with_cases():
    u = unit()
    changed = copy.deepcopy(u)
    next(i for i in changed["interactions"] if i["id"] == "interaction/cash-scenario")["variants"][0]["parameters"][
        "nodes"][0]["options"][0]["feedback"] = "Geänderte Rückmeldung."
    assert assessment_revision(changed) != assessment_revision(u)
    other = json.loads((FIXTURE.parent / "experience_reference.json").read_text(encoding="utf-8"))
    import hashlib
    items = [{"id": t["id"], "prompt": t["prompt"], "solution": t["solution"], "rubric": t["rubric"],
              "hints": t.get("hints", []), "competency_ids": t["competency_ids"],
              "machine_check": t.get("machine_check"), "role": t.get("role", "core")} for t in other["assessments"]]
    payload = {"unit_id": other["unit_id"], "assessments": sorted(items, key=lambda t: t["id"]),
               "misconceptions": sorted(other.get("misconceptions", []), key=lambda t: t["id"])}
    legacy = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":")).encode("utf-8")).hexdigest()
    assert assessment_revision(other) == legacy   # no authored case: stored learner progress is not archived


# ------------------------------------------------------------------ real browser

def _browser(p):
    return p.chromium.launch(headless=True, args=["--no-sandbox"])


def test_business_models_prediction_gate_in_real_browser(tmp_path):
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright
    ir.publish(unit(), tmp_path)
    with sync_playwright() as p:
        browser = _browser(p)
        try:
            page = browser.new_page()
            # scroll-driven step selection would race the explicit Weiter clicks in a headless viewport
            page.add_init_script("delete window.IntersectionObserver")
            requests = []
            page.on("request", lambda r: requests.append(r.url))
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((tmp_path / "Interaktiv" / "index.html").as_uri())
            cap_root = page.locator("#interaction-interaction-cap-table")
            assert "Serie A" in cap_root.locator(".variant-question").inner_text()
            assert cap_root.locator(".reveal").is_disabled()
            assert cap_root.locator(".story-scenes").is_hidden()
            cap_root.locator(".check").click()
            assert "finite numerical prediction" in cap_root.locator(".result").inner_text()
            assert cap_root.locator(".story-scenes").is_hidden()
            cap_root.locator(".prediction").fill("49,0 %")
            cap_root.locator(".check").click()
            assert cap_root.locator(".story-scenes").is_visible()
            assert cap_root.locator(".stage .bm-table").count() == 1
            assert cap_root.locator(".stage .bm-stack-bar .bm-seg").count() == 2
            cap_root.locator(".reveal").click()
            text = cap_root.locator(".result").inner_text()
            assert "Prediction matches" in text and "49,00 %" in text
            cap_root.locator(".variant-picker").select_option("1")
            assert cap_root.locator(".reveal").is_disabled()
            assert "Preis je Anteil" in cap_root.locator(".variant-question").inner_text()
            cap_root.locator(".prediction").fill("3,50")
            cap_root.locator(".check").click()
            cap_root.locator(".reveal").click()
            assert "Prediction matches" in cap_root.locator(".result").inner_text()

            ue = page.locator("#interaction-interaction-unit-economics")
            ue.locator(".prediction").fill("1")
            ue.locator(".check").click()
            ue.locator(".reveal").click()
            assert "Prediction differs" in ue.locator(".result").inner_text()
            assert "2,08" in ue.locator(".result").inner_text()

            lp = page.locator("#interaction-interaction-liquidity")
            lp.locator(".prediction").fill("2")
            lp.locator(".check").click()
            for _ in range(3):
                lp.locator(".next").click()
            assert lp.locator(".stage .bm-bar-list li").count() == 6
            assert lp.locator(".stage .bm-bar-list li.is-focus").count() == 1
            lp.locator(".reveal").click()
            assert "Prediction matches" in lp.locator(".result").inner_text()
            assert errors == []
            assert all(x.startswith("file://") for x in requests), requests
        finally:
            browser.close()


def test_authored_case_keyboard_flow_evidence_and_restore(tmp_path):
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright
    u = unit()
    ir.publish(u, tmp_path)
    with sync_playwright() as p:
        browser = _browser(p)
        try:
            page = browser.new_page(accept_downloads=True)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((tmp_path / "Interaktiv" / "index.html").as_uri())
            case = page.locator("#interaction-interaction-term-sheet-case")
            assert "Software-Start-up" in case.locator(".case-situation").inner_text()
            assert case.locator(".case-commit").is_disabled()
            assert case.locator(".case-fb").count() == 0           # no feedback before a committed choice
            # keyboard only: arrow keys select a radio, Tab reaches the commit button, Enter commits
            case.locator(".case-option input").first.focus()
            page.keyboard.press("ArrowDown")                         # -> "effective" (best)
            assert case.locator(".case-commit").is_enabled()
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement.className") == "case-commit"
            page.keyboard.press("Enter")
            fb = case.locator(".case-fb")
            assert "Beste Option (Autorensicht)" in fb.inner_text()
            assert "Bewertungskriterium" in fb.inner_text()
            assert case.locator(".case-option input").first.is_disabled()   # committed: no silent re-choice
            case.locator(".case-next").click()
            case.locator(".case-option").nth(2).click()              # weak option, linked misconception
            case.locator(".case-commit").click()
            assert "Schwach" in fb.inner_text() and "Optionspool vergessen" in fb.inner_text()
            case.locator(".case-next").click()
            case.locator(".case-option").first.click()
            case.locator(".case-commit").click()
            assert case.locator(".case-final").is_visible()
            assert case.locator(".case-save").is_disabled()
            assert case.locator(".case-rubric").is_hidden()
            case.locator(".case-justification").fill("Private Begründung: A ist besser, 80 % statt 63,3 %.")
            case.locator(".case-save").click()
            assert case.locator(".case-rubric").is_visible()
            assert case.locator(".case-criterion").count() == 3
            assert "UNVERIFIED" in case.locator(".case-status").inner_text()
            assert case.locator(".case-path li").count() == 3
            with page.expect_download() as d:
                page.locator("#evidence-export").click()
            log = json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
            assert [e["type"] for e in log["events"]] == ["case_choice"] * 3 + ["case_justification"]
            assert "Private Begründung" not in json.dumps(log, ensure_ascii=False)
            summary = summarize(log, u)
            assert summary["cases"]["interaction/term-sheet-case"]["status"] == "JUSTIFICATION_UNVERIFIED"
            assert summary["mastery"] == "NOT_EVALUATED"
            page.reload()
            case = page.locator("#interaction-interaction-term-sheet-case")
            assert case.locator(".case-path li").count() == 3
            assert case.locator(".case-justification").get_attribute("readonly") is not None
            assert "Private Begründung" in case.locator(".case-justification").input_value()
            case.locator(".case-restart").click()
            assert case.locator(".case-path li").count() == 0 and case.locator(".case-final").is_hidden()
            assert errors == []
        finally:
            browser.close()


def _luminance(css):
    import re
    r, g, b = [int(x) / 255 for x in re.findall(r"\d+", css)[:3]]
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_dark_and_light_mode_use_consistent_tokens(tmp_path, scheme):
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright
    ir.publish(unit(), tmp_path)
    with sync_playwright() as p:
        browser = _browser(p)
        try:
            page = browser.new_page(color_scheme=scheme)
            page.goto((tmp_path / "Interaktiv" / "index.html").as_uri())
            probe = page.evaluate("""() => {
              const cs = e => getComputedStyle(document.querySelector(e));
              return {body: cs('body').backgroundColor, ink: cs('body').color, card: cs('.card').backgroundColor,
                      field: cs('textarea').backgroundColor, fieldInk: cs('textarea').color,
                      option: cs('.case-option').backgroundColor, optionInk: cs('.case-option').color,
                      situation: cs('.case-situation').backgroundColor};
            }""")
            for bg, fg in (("body", "ink"), ("card", "ink"), ("field", "fieldInk"), ("option", "optionInk"),
                           ("situation", "ink")):
                hi, lo = sorted((_luminance(probe[bg]), _luminance(probe[fg])), reverse=True)
                assert (hi + 0.05) / (lo + 0.05) >= 4.5, (scheme, bg, probe)
            dark = _luminance(probe["body"]) < 0.05
            assert dark == (scheme == "dark"), probe
            assert (_luminance(probe["card"]) < 0.05) == dark
        finally:
            browser.close()
