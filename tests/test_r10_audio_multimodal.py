"""R10 audio/multimodal: policy contract, evidence register and practice-reference checks.

Passing these checks says nothing about scientific correctness or learning effect. Every
policy stays a design hypothesis with learning_evaluation NOT_RUN; documented product
features (PRACTICE_REFERENCE) never count as learning-effect evidence.
"""
import re
import unittest

import test_r1_learning_policies as r1

WORKSTREAMS = r1.ROOT / "docs" / "research" / "workstreams"
R10 = WORKSTREAMS / "r10"
R10_EVIDENCE = R10 / "r10_evidence.json"
R10_POLICIES = R10 / "r10_policies.json"
R10_DOC = WORKSTREAMS / "R10_AUDIO_MULTIMODAL.md"
REGISTERS = r1.R1_REGISTERS + (WORKSTREAMS / "r2" / "r2_evidence.json", WORKSTREAMS / "r7" / "r7_evidence.json",
                               WORKSTREAMS / "r9" / "r9_evidence.json", R10_EVIDENCE)
CATEGORIES = ["EMPIRICAL_STRONG", "EMPIRICAL_CONDITIONAL", "THEORETICAL_MODEL", "PRACTICE_REFERENCE",
              "DESIGN_HYPOTHESIS", "REJECTED"]
DOC_CLASSES = {"vendor_documentation", "technical_documentation", "repository_metadata", "licence_text", "model_card"}


class R10PolicyContract(r1.R1PolicyContract):
    POLICY_FILE = R10_POLICIES
    REGISTERS = REGISTERS
    REQUIRE_ALL_RULES_REVIEWED = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.r10 = {e["source_id"]: e for e in r1.load(R10_EVIDENCE)["entries"]}

    def test_policy_ids_are_r10(self):
        for p in self.policies:
            self.assertRegex(p["id"], r"^R10-POL-\d{2}$")

    def test_evidence_category_uses_constitution_vocabulary(self):
        self.assertEqual(self.doc["evidence_category_scale"], CATEGORIES)
        for p in self.policies:
            self.assertIn(p["evidence_category"], CATEGORIES, p["id"])

    def test_practice_references_never_support_an_empirical_claim(self):
        for p in self.policies:
            for e in p["evidence"]:
                entry = self.r10.get(e["source_id"])
                if entry and entry.get("evidence_status") == "PRACTICE_REFERENCE" and e["relation"] == "supports":
                    self.assertEqual(p["certainty"]["level"], "normative", "%s: %s" % (p["id"], e["source_id"]))
                    self.assertNotIn(p["evidence_category"], CATEGORIES[:3], p["id"])

    def test_consumed_audio_is_never_competence_evidence(self):
        not_evidence = " ".join(self.doc["shared_measurement_contract"]["not_evidence"])
        for phrase in ("Abspielen", "Abspieldauer", "gesprochene Antworten", "Zufriedenheit"):
            self.assertIn(phrase, not_evidence)
        rule = next(p for p in self.policies if p["id"] == "R10-POL-02")
        self.assertIn("nie", rule["title"])

    def test_tts_policy_excludes_unofficial_and_cloud_backends(self):
        tts = next(p for p in self.policies if p["id"] == "R10-POL-08")["recommendation"]
        for backend in ("none", "macos_say", "piper", "command"):
            self.assertIn(backend, tts)
        self.assertIn("Ausgeschlossen: edge-tts", tts)
        self.assertIn("de_DE-thorsten-medium", tts)
        self.assertIn("non-commercial", self.r10["apple2024macos_sla_voices"]["documented_features"][0])
        self.assertIn("deprecated", " ".join(self.r10["gcloud2026_podcastapi"]["documented_features"]))

    def test_learning_styles_stay_rejected(self):
        rejected = " ".join(r["claim"] for r in self.doc["rejected"])
        self.assertIn("Lerntyp", rejected)
        for p in self.policies:
            for link in p["kb_rule_links"]:
                if link["rule_id"] == "LS-R1":
                    self.assertEqual(link["relation"].split()[0], "retains", p["id"])


class R10EvidenceRegister(r1.R1EvidenceRegisters):
    REGISTERS = (R10_EVIDENCE,)

    @classmethod
    def setUpClass(cls):
        cls.doc = r1.load(R10_EVIDENCE)
        cls.entries = cls.doc["entries"]

    def test_documents_are_practice_references_without_learning_effect(self):
        for e in self.entries:
            if e["source_type"] in DOC_CLASSES:
                self.assertEqual(e["evidence_status"], "PRACTICE_REFERENCE", e["source_id"])
                self.assertFalse(e["may_support_learning_effect"], e["source_id"])
                self.assertEqual(e["verdict"], "not_empirical", e["source_id"])

    def test_metadata_only_never_supports_learning_effect(self):
        for e in self.entries:
            if e["access"]["level"] == "metadata":
                self.assertFalse(e["may_support_learning_effect"], e["source_id"])
                self.assertEqual(e["verdict"], "unresolved", e["source_id"])

    def test_notebooklm_sources_are_official_google_domains(self):
        for e in self.entries:
            if e["source_id"].startswith(("google", "gcloud")):
                self.assertRegex(e["doi_or_url"], r"^https://(support\.google\.com|blog\.google|docs\.cloud\.google\.com)/",
                                 e["source_id"])

    def test_questions_answered_and_exclusions_logged(self):
        covered = {q for e in self.entries for q in e["r10_questions"]}
        self.assertEqual(covered, set(range(1, 12)))
        self.assertTrue(self.doc["excluded"] and self.doc["search_log"])
        self.assertEqual(self.doc["independent_review"], "pending")


class R10ResourceCardsAndDocs(unittest.TestCase):

    def test_notebooklm_card_is_benchmark_baseline_and_practice_reference(self):
        card = next(c for c in r1.load(WORKSTREAMS / "r9" / "r9_resources.json")["resources"] if c["id"] == "RES-NOTEBOOKLM")
        self.assertEqual(card["evidence_status"], "PRACTICE_REFERENCE")
        self.assertEqual(card["benchmark_role"]["value"], "baseline")
        self.assertTrue(all(not c["supports_learning_effect"] for c in card["claims"]))
        self.assertTrue(any("Audio Overviews" in c["text"] for c in card["claims"]))
        mirror = next(r for r in r1.load(WORKSTREAMS / "r7" / "r7_resources.json")["preserved_pointers"]
                      if r.get("r9_card") == "RES-NOTEBOOKLM")
        self.assertEqual(mirror["evidence_status"], "PRACTICE_REFERENCE")
        self.assertIn("baseline", mirror["benchmark_role"])

    def test_synthesis_separates_the_six_evidence_categories(self):
        text = R10_DOC.read_text(encoding="utf-8")
        for marker in ("Robust", "Kontextabhängig", "Theorie", "Praxisreferenz", "Designhypothese", "Verworfen"):
            self.assertIn(marker, text)
        for p in r1.load(R10_POLICIES)["policies"]:
            self.assertIn(p["id"], text)

    def test_no_local_paths_or_secrets_in_r10_files(self):
        for f in list(R10.glob("*.json")) + [R10_DOC]:
            text = f.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"/Users/|[A-Z]:\\\\|/private/tmp|/home/[a-z]|AppData", f.name)
            self.assertNotRegex(text, r"sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}", f.name)


if __name__ == "__main__":
    unittest.main()
