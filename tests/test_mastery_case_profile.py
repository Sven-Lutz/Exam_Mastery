"""Subject-adaptive quality gates and author prompt (case-based profile): profile resolution from the unit's own
declarations, the case/argument gates (positive and negative case each), unchanged formal gating, the optional
em-experience-v1 fields, the course/chapter subject setting and the subject-source register in the author prompt.
Synthetic, public-safe data only; no network, no model calls."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from exam_mastery.learning.experience import validate  # noqa: E402
from exam_mastery.mastery import MasteryError  # noqa: E402
from exam_mastery.mastery import authoring as A  # noqa: E402
from exam_mastery.mastery import courses as C  # noqa: E402
from exam_mastery.mastery import quality as Q  # noqa: E402
from test_mastery_quality_gates import good_unit  # noqa: E402

SITUATION = ("Ein Gründerteam aus drei Personen entwickelt eine App für die Lieferplanung kleiner Bäckereien. Es hat "
             "40 000 Euro Ersparnisse, zwei zahlende Pilotkunden und ein Angebot eines Investors über 150 000 Euro "
             "für 20 Prozent der Anteile. ")
ANSWER = ("Die Bewertung folgt den Kriterien Kapitalbedarf, Kontrolle und Lernfortschritt. Angewandt auf den Fall "
          "deckt das Eigenkapital die nächsten zwölf Monate nicht, die Pilotkunden belegen aber Zahlungsbereitschaft. "
          "Unter der Annahme, dass die Pilotkunden verlängern, ist eine kleinere Runde vertretbar; alternativ ist auch "
          "eine Förderung zulässig. Die Empfehlung gilt nur, sofern der Investor keine Vetorechte verlangt.")


def case_unit():
    """Synthetic case-based unit (knowledge modes economic/practical) that satisfies every unit-level gate."""
    comp_eval, comp_calc = "ent/financing-choice", "ent/contribution-margin"
    argument = {"title": "Finanzierung abwägen", "kind": "argument", "given": "Ein Team mit zwei Pilotkunden.",
                "result": "Eine kleine Runde ist unter Annahmen vertretbar.",
                "steps": [{"phase": "claim", "statement": "Fremdkapital ist hier ungeeignet.",
                           "justification": "Keine Sicherheiten.", "claim_ids": ["claim/plan"]},
                          {"phase": "criteria", "statement": "Kriterien: Kapitalbedarf, Kontrolle, Lernen.",
                           "justification": "Bezugsrahmen aus der Vorlesung.", "claim_ids": ["claim/plan"]},
                          {"phase": "application", "statement": "Der Kapitalbedarf übersteigt die Ersparnisse.",
                           "justification": "Zahlen des Falls.", "claim_ids": ["claim/plan"]},
                          {"phase": "conclusion", "statement": "Eine kleine Runde ist vertretbar.",
                           "justification": "Abwägung der Kriterien.", "claim_ids": ["claim/plan"]},
                          {"phase": "limits", "statement": "Gilt nicht bei Vetorechten des Investors.",
                           "justification": "Kontrollkriterium.", "claim_ids": ["claim/plan"]}]}
    teach = [
        {"id": "teach/why-financing", "section_title": "Warum die Finanzierungsform eine Entscheidung ist",
         "content": "Problem: Welche Finanzierung passt zu welchem Vorhaben? Ein Fallbeispiel zeigt die Abwägung.",
         "competency_ids": [comp_eval], "claim_ids": ["claim/plan"],
         "blocks": [{"type": "definition", "term": "Eigenkapital", "md": "Kapital gegen Anteile."},
                    {"type": "derivation"},
                    {"type": "box", "kind": "pitfall", "md": "Mehr Kapital ist nicht immer besser."}],
         "derivation": argument},
        {"id": "teach/margin", "section_title": "Wozu der Deckungsbeitrag dient",
         "content": "Problem: Trägt ein Produkt seine Kosten? Beispiel: 12 - 9 = 3 Euro je Stück.",
         "competency_ids": [comp_calc], "claim_ids": ["claim/margin"],
         "blocks": [{"type": "box", "kind": "key", "md": "Deckungsbeitrag je Stück: Preis minus variable Kosten."},
                    {"type": "box", "kind": "pitfall", "md": "Fixkosten gehören nicht in den Stückdeckungsbeitrag."}]},
    ]
    stages = ["worked_example", "guided", "independent", "transfer", "exam"]
    tasks = []
    for st in stages:
        tasks.append({"id": f"task/eval-{st}", "stage": st, "role": "core", "competency_ids": [comp_eval],
                      "prompt": SITUATION + "Beurteilen Sie, welche Finanzierung das Team wählen sollte.",
                      "solution": ANSWER,
                      "solution_steps": [["Kriterien benennen", "Bezugsrahmen"], ["Auf den Fall anwenden", "Zahlen"]],
                      "rubric": [{"criterion": "Kriterien mit Quelle", "points": 2},
                                 {"criterion": "Anwendung, auch über andere Kriterien zulässig", "points": 2}]})
    tasks.append({"id": "task/margin-worked", "stage": "worked_example", "role": "core", "competency_ids": [comp_calc],
                  "prompt": "Berechnen Sie den Deckungsbeitrag bei Preis 12 und variablen Kosten 9.",
                  "solution": "12 - 9 = 3",
                  "solution_steps": [["Deckungsbeitrag = Preis - variable Kosten", "Definition"],
                                     ["12 - 9 = 3", "Einsetzen"]],
                  "rubric": [{"criterion": "Ansatz", "points": 1}, {"criterion": "Ergebnis", "points": 1}]})
    tasks += [{"id": f"task/error-{k}", "stage": "guided", "role": "contrast", "competency_ids": [comp_eval],
               "prompt": "Finden Sie den Fehlschluss in dieser Empfehlung eines Beraters.",
               "solution": "Der Berater schließt von einem einzigen Pilotkunden auf den Markt; richtig ist, die "
                           "Zahlungsbereitschaft mehrerer Kunden zu prüfen, alternativ über Vorbestellungen.",
               "rubric": [{"criterion": "Fehlschluss benannt", "points": 1}, {"criterion": "Korrektur", "points": 1}]}
              for k in (1, 2)]
    return {
        "schema": "em-experience-v1", "unit_id": "test/case-good", "title": "Synthetische Fall-Einheit",
        "knowledge_modes": ["economic", "practical"], "source_mode": "grounded",
        "sources": [{"id": "lecture/v2", "kind": "lecture", "locator": "Vorlesung 2, Folie 7"},
                    {"id": "lit/planning", "kind": "literature", "locator": "Synthetische Metaanalyse, Abstract"}],
        "claims": [{"id": "claim/plan", "text": "Finanzierung folgt Kapitalbedarf, Kontrolle und Lernen.",
                    "source_refs": ["lecture/v2"], "evidence_status": "verified"},
                   {"id": "claim/margin", "text": "Deckungsbeitrag = Preis - variable Kosten",
                    "source_refs": ["lit/planning"], "evidence_status": "verified"}],
        "competencies": [{"id": comp_eval, "operation": "evaluate", "prerequisites": []},
                         {"id": comp_calc, "operation": "calculate", "prerequisites": []}],
        "teaching": teach, "assessments": tasks,
        "cards": [{"key": "ent/financing-card", "kind": "mechanism",
                   "front": "Warum spricht fehlende Sicherheit gegen einen Bankkredit?",
                   "answer": "Weil die Bank ohne Sicherheit das Ausfallrisiko trägt.", "context": "Gründungsfinanzierung.",
                   "competency_ids": [comp_eval]}],
        "interactions": [{"id": "interaction/financing", "type": "case_reasoning", "model_ref": "financing_case",
                          "prediction_prompt": "Welche Finanzierung empfehlen Sie dem Team und warum genau?",
                          "feedback_rule": "Vergleich mit den drei Kriterien Kapitalbedarf, Kontrolle und Lernen.",
                          "transfer_prompt": "Übertragen Sie die Abwägung auf ein Team ohne Pilotkunden.",
                          "competency_ids": [comp_eval, comp_calc]}],
        "misconceptions": [{"id": "more-capital", "competency_ids": [comp_eval]}],
        "authorship": {"human_status": "HUMAN_REVIEW_PENDING"}, "divergences": [],
    }


def gates_of(report):
    return {f["gate"] for f in report["findings"]}


def status(report, gid):
    return next(g["status"] for g in report["gates"] if g["id"] == gid)


class Profile(unittest.TestCase):
    def test_profile_from_declarations_not_names(self):
        self.assertEqual(Q.subject_profile(case_unit()), ("case_based", "knowledge_modes"))
        self.assertEqual(Q.subject_profile(good_unit()), ("formal", "default"))
        u = case_unit()
        u["subject_profile"] = "formal"
        self.assertEqual(Q.subject_profile(u), ("formal", "explicit"))
        u = good_unit()
        u["subject_profile"] = "case_based"
        self.assertEqual(Q.subject_profile(u), ("case_based", "explicit"))
        u = case_unit()
        u["title"] = u["unit_id"] = "Mathematik"                          # names never decide
        u["knowledge_modes"] = ["economic", "computational"]               # a formal mode keeps the formal gates
        self.assertEqual(Q.subject_profile(u)[0], "formal")
        for name in ("experience_finance_reference", "experience_attention_reference", "experience_binomial_reference",
                     "experience_reference"):
            unit = json.loads((REPO / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(Q.subject_profile(unit)[0], "formal", name)

    def test_good_case_unit_has_no_unit_level_findings(self):
        r = Q.check(case_unit())
        self.assertEqual(r["findings"], [], json.dumps(r["findings"], ensure_ascii=False, indent=1))
        self.assertEqual(r["subject_profile"], {"profile": "case_based", "basis": "knowledge_modes"})
        for gid in ("TB-FRAMEWORK", "WB-CASE", "WB-ASSUMPTIONS", "IA-SCENE", "TB-CHAIN"):
            self.assertEqual(status(r, gid), "pass", gid)
        self.assertIn("fallbasiert", Q.to_markdown(r))
        self.assertIn("fallbasiert", Q.to_html(r))

    def test_formal_unit_unchanged(self):
        r = Q.check(good_unit())
        self.assertEqual(r["findings"], [])
        for gid in ("TB-FRAMEWORK", "WB-CASE", "WB-ASSUMPTIONS"):
            self.assertEqual(status(r, gid), "not_checked", gid)

    def test_explicit_formal_override_restores_math_gates(self):
        u = case_unit()
        u["subject_profile"] = "formal"
        r = Q.check(u)
        self.assertIn("Keine Mastery-Motion-Szene", next(f["message"] for f in r["findings"] if f["gate"] == "IA-SCENE"))
        chain = [f for f in r["findings"] if f["gate"] == "TB-CHAIN"]
        self.assertFalse(chain)        # evaluate needs no derivation in the formal profile; calculate has worked steps


class CaseGates(unittest.TestCase):
    def assertFinds(self, unit, gid, severity=None):
        r = Q.check(unit)
        hits = [f for f in r["findings"] if f["gate"] == gid]
        self.assertTrue(hits, f"{gid} not found: {gates_of(r)}")
        if severity:
            self.assertEqual({f["severity"] for f in hits}, {severity})
        self.assertEqual(status(r, gid), "fail")
        return hits

    def test_chain_argument_phases(self):
        u = case_unit()
        d = u["teaching"][0]["derivation"]
        d["steps"] = [s for s in d["steps"] if s["phase"] != "limits"]
        msg = self.assertFinds(u, "TB-CHAIN", "major")[0]["message"]
        self.assertIn("(4) Argumentationskette", msg)
        self.assertIn("Grenzen/Gegenposition", msg)
        self.assertNotIn("These", msg)
        u["teaching"][0]["blocks"].append({"type": "box", "kind": "limit", "md": "Gilt nicht bei Vetorechten."})
        self.assertNotIn("TB-CHAIN", gates_of(Q.check(u)))               # a limit box closes the chain
        u = case_unit()
        u["teaching"][0].pop("derivation")
        u["teaching"][0]["blocks"] = [b for b in u["teaching"][0]["blocks"] if b["type"] != "derivation"]
        msg = self.assertFinds(u, "TB-CHAIN")[0]["message"]
        self.assertIn("These", msg)
        self.assertIn("Kompetenz ent/financing-choice", self.assertFinds(u, "TB-CHAIN")[0]["location"])
        u = case_unit()
        u["teaching"][0]["derivation"]["kind"] = "derivation"             # a proof does not replace an argument
        for s in u["teaching"][0]["derivation"]["steps"]:
            s.pop("phase")
        self.assertIn("Argumentationskette", self.assertFinds(u, "TB-CHAIN")[0]["message"])

    def test_calculate_needs_derivation_only_with_formula_claim(self):
        u = case_unit()
        u["assessments"] = [a for a in u["assessments"] if a["id"] != "task/margin-worked"]
        u["assessments"][0]["competency_ids"].append("ent/contribution-margin")   # keep a worked example, no steps
        u["assessments"][0].pop("solution_steps")
        hits = [f for f in Q.check(u)["findings"] if f["gate"] == "TB-CHAIN"
                and f["location"] == "Kompetenz ent/contribution-margin"]
        self.assertTrue(hits and "(4) Herleitung/Beweis" in hits[0]["message"], hits)
        u["claims"][1]["text"] = "Der Deckungsbeitrag misst, was ein Stück zu den Fixkosten beiträgt."
        hits = [f for f in Q.check(u)["findings"] if f["gate"] == "TB-CHAIN"
                and f["location"] == "Kompetenz ent/contribution-margin"]
        self.assertEqual(hits, [])

    def test_scene_requires_substantive_case_interaction(self):
        u = case_unit()
        u["interactions"][0]["feedback_rule"] = "Vergleichen."
        self.assertIn("Fall- oder Entscheidungsinteraktion", self.assertFinds(u, "IA-SCENE", "major")[0]["message"])
        u = case_unit()
        u["interactions"][0]["type"] = "code_trace"
        self.assertFinds(u, "IA-SCENE")
        u = case_unit()
        u["interactions"][0]["type"] = "scenario_decision"
        self.assertNotIn("IA-SCENE", gates_of(Q.check(u)))
        u = case_unit()                                     # a mathematical model with a Motion scene also satisfies it
        base = good_unit()
        u["interactions"] = [dict(base["interactions"][0], competency_ids=["ent/financing-choice"])]
        self.assertNotIn("IA-SCENE", gates_of(Q.check(u)))

    def test_find_error_accepts_faulty_argument(self):
        u = case_unit()
        for a in u["assessments"]:
            if a["role"] == "contrast":
                a["role"] = "core"
        self.assertEqual(status(Q.check(u), "WB-FIND-ERROR"), "pass")      # prompt: 'Fehlschluss in dieser Empfehlung'
        for a in u["assessments"]:
            if a["id"].startswith("task/error-"):
                a["prompt"] = "Prüfen Sie die Empfehlung des Beraters an das Team."
        self.assertEqual(status(Q.check(u), "WB-FIND-ERROR"), "pass")
        u["assessments"] = [a for a in u["assessments"] if a["id"] != "task/error-2"]
        self.assertIn("Nur 1", self.assertFinds(u, "WB-FIND-ERROR")[0]["message"])

    def test_framework_needs_external_source(self):
        u = case_unit()
        u["sources"].append({"id": "own", "kind": "own_derivation", "locator": "Eigene Abwägung"})
        u["claims"].append({"id": "claim/own", "text": "Eigene Kriterien.", "source_refs": ["own"],
                            "evidence_status": "verified"})
        u["teaching"][0]["derivation"]["steps"][1]["claim_ids"] = ["claim/own"]
        hits = self.assertFinds(u, "TB-FRAMEWORK", "major")
        self.assertEqual(hits[0]["location"], "Abschnitt teach/why-financing, Schritt 2")
        u["teaching"][0]["derivation"]["steps"][1]["claim_ids"] = ["claim/own", "claim/plan"]
        self.assertEqual(status(Q.check(u), "TB-FRAMEWORK"), "pass")

    def test_case_task_completeness(self):
        u = case_unit()
        task = u["assessments"][2]                                          # independent
        task["prompt"] = "Welche Finanzierung passt?"
        task["solution"] = "Eigenkapital."
        task["solution_steps"] = [["Kurz", "kurz"]]
        task["rubric"] = [{"criterion": "Ergebnis", "points": 1}]
        msg = self.assertFinds(u, "WB-CASE", "major")[0]["message"]
        for part in ("keine konkrete Situation", "Musterantwort", "Rubrik"):
            self.assertIn(part, msg)
        self.assertNotIn("kein Auftrag", msg)
        task["prompt"] = SITUATION + "Die Entscheidung steht an."            # situation without a task
        self.assertIn("kein Auftrag", self.assertFinds(u, "WB-CASE")[0]["message"])
        u = case_unit()
        u["assessments"][0]["prompt"] = "Kurz."                              # worked examples are not case tasks
        self.assertNotIn("WB-CASE", gates_of(Q.check(u)))

    def test_recommendation_names_assumptions(self):
        u = case_unit()
        u["assessments"][3]["solution"] = ("Ich empfehle die kleine Runde, weil sie Kontrolle und Kapitalbedarf am "
                                           "besten ausgleicht und das Team damit schneller lernt als mit einem Kredit. "
                                           "Alternativ ist eine Förderung möglich, die den gleichen Zweck erfüllt und "
                                           "dem Team mehr Zeit für Gespräche mit weiteren Kunden lässt.")
        hits = self.assertFinds(u, "WB-ASSUMPTIONS", "minor")
        self.assertEqual(hits[0]["location"], "Aufgabe task/eval-transfer")
        u["assessments"][3]["rubric"].append({"criterion": "Nennt die Annahme verlängerter Pilotverträge", "points": 1})
        self.assertEqual(status(Q.check(u), "WB-ASSUMPTIONS"), "pass")

    def test_abstract_locator_for_literature_only(self):
        u = case_unit()
        u["teaching"][0].pop("derivation")
        u["teaching"][0]["blocks"] = [b for b in u["teaching"][0]["blocks"] if b["type"] != "derivation"]
        self.assertNotIn("TB-PROOF", gates_of(Q.check(u)))                  # literature read as abstract: located
        u["sources"][1]["locator"] = "Synthetische Metaanalyse"
        u["sources"][0]["locator"] = "Vorlesung 2, Abstract"
        hits = self.assertFinds(u, "TB-PROOF")
        self.assertEqual({h["location"] for h in hits}, {"Aussage claim/plan", "Aussage claim/margin"})


class Schema(unittest.TestCase):
    def unit(self):
        u = json.loads((REPO / "fixtures" / "experience_reference.json").read_text(encoding="utf-8"))
        return u, next(t for t in u["teaching"] if t.get("derivation"))

    def test_subject_profile_field(self):
        u, _ = self.unit()
        self.assertTrue(validate(u)["valid"], validate(u)["errors"])
        u["subject_profile"] = "case_based"
        self.assertTrue(validate(u)["valid"])
        u["subject_profile"] = "business"
        self.assertIn("subject_profile: expected one of formal, case_based", validate(u)["errors"])

    def test_argument_derivation(self):
        u, sec = self.unit()
        d = sec["derivation"]
        d["kind"] = "argument"
        r = validate(u)
        self.assertFalse(r["valid"])
        self.assertTrue(any("argument step needs a phase" in e for e in r["errors"]))
        for step, phase in zip(d["steps"], Q.ARGUMENT_PHASES * 8):
            step["phase"] = phase
        self.assertTrue(validate(u)["valid"], validate(u)["errors"])
        d["kind"] = "proof"
        self.assertTrue(any("phase only in an argument" in e for e in validate(u)["errors"]))
        d["kind"] = "essay"
        self.assertTrue(any("kind must be one of" in e for e in validate(u)["errors"]))


class SubjectSetting(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "Mastery"
        cdir = self.home / "courses" / "kurs"
        cdir.mkdir(parents=True)
        (cdir / "course.json").write_text(json.dumps({
            "schema": C.COURSE_SCHEMA, "slug": "kurs", "title": "Kurs", "source_root": "",
            "chapters": [{"id": "k01", "title": "Finanzierung", "order": 1}]}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_registers_and_setting(self):
        self.assertIn("entrepreneurship", C.subject_registers())
        self.assertEqual(len(C.subject_register("entrepreneurship")["sources"]), 22)
        self.assertIsNone(C.subject_register("../secrets"))
        with self.assertRaises(MasteryError):
            C.set_subject("kurs", "unbekannt", home=self.home)
        with self.assertRaises(MasteryError):
            C.set_subject("kurs", "entrepreneurship", profile="business", home=self.home)
        r = C.set_subject("kurs", "entrepreneurship", "case_based", home=self.home)
        self.assertEqual((r["subject"], r["subject_profile"]), ("entrepreneurship", "case_based"))
        r = C.set_subject("kurs", "patentrecht", chapter="k01", home=self.home)
        self.assertEqual(r["chapter_subject"], "patentrecht")
        _, course = C.load_course("kurs", self.home)
        self.assertEqual(C.course_subject(course, course["chapters"][0]), ("patentrecht", "case_based"))
        self.assertEqual(C.course_subject(course), ("entrepreneurship", "case_based"))
        C.set_subject("kurs", None, None, home=self.home)
        _, course = C.load_course("kurs", self.home)
        self.assertEqual(C.course_subject(course), (None, None))
        from exam_mastery.mastery.__main__ import main
        self.assertEqual(main(["--home", str(self.home), "subject", "kurs", "entrepreneurship", "--profile", "case_based"]), 0)
        _, course = C.load_course("kurs", self.home)
        self.assertEqual(C.course_subject(course), ("entrepreneurship", "case_based"))
        self.assertEqual(main(["--home", str(self.home), "subject", "kurs", "--clear"]), 0)
        _, course = C.load_course("kurs", self.home)
        self.assertEqual(C.course_subject(course), (None, None))
        self.assertEqual(main(["--home", str(self.home), "subject", "kurs", "unbekannt"]), 1)


class Prompt(unittest.TestCase):
    def prompt(self, course, action="author", prev=None):
        with tempfile.TemporaryDirectory() as tmp:
            chdir = Path(tmp)
            if prev is not None:
                (chdir / "unit.json").write_text(json.dumps(prev), encoding="utf-8")
            ch = {"id": "k01", "title": "Finanzierung", "unit_id": "course/kurs/k01"}
            return A.build_prompt({"slug": "kurs", "title": "Kurs", **course}, ch, chdir, action, "packet.json",
                                  ch["unit_id"])

    def test_default_prompt_unchanged(self):
        p = self.prompt({})
        self.assertIn("Herleitung/Beweis (jeder Schritt begründet, Annahmen benannt)", p)
        self.assertIn("(sympy/numpy)", p)
        for absent in ("Fachprofil", "Argumentationskette", "Fachliteratur"):
            self.assertNotIn(absent, p)

    def test_case_profile_and_register(self):
        p = self.prompt({"subject": "entrepreneurship", "subject_profile": "case_based"})
        for needle in ("Fachprofil: fallbasiert", "\"kind\": \"argument\"", "phase", "Fallaufgaben",
                       "numerische Lösungsprüfung", "machine_check", "Juristische Subsumtion", "case_reasoning",
                       "Zugelassene Fachliteratur (Register entrepreneurship, geprüft)", "[brinckmann2010]",
                       "Effektgrößen NICHT verwenden", "gelesen: abstract", "check-draft", "HUMAN_REVIEW_PENDING"):
            self.assertIn(needle, p)
        self.assertNotIn("(sympy/numpy)", p)
        self.assertEqual(p.count("\n- ["), 22)

    def test_register_without_profile_and_unknown_subject(self):
        p = self.prompt({"subject": "patentrecht"})
        self.assertIn("[epo-guidelines-g-vii-5]", p)
        self.assertIn("(sympy/numpy)", p)
        p = self.prompt({"subject": "kein-register"})
        self.assertIn("Kein geprüftes Quellenregister", p)

    def test_revise_derives_profile_from_previous_unit(self):
        self.assertIn("Fachprofil: fallbasiert", self.prompt({}, "revise", prev=case_unit()))
        self.assertNotIn("Fachprofil", self.prompt({}, "revise", prev=good_unit()))
        self.assertNotIn("Fachprofil", self.prompt({"subject_profile": "formal"}, "revise", prev=case_unit()))


if __name__ == "__main__":
    unittest.main()
