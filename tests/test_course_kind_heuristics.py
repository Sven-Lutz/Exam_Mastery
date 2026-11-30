"""Course import: file-kind heuristics must not be fooled by ordinary words or identifiers on a title page."""
from exam_mastery.mastery.courses import classify_kind


def _page(title, text=""):
    return [{"title": title, "text": text}]


def test_aufloesung_in_prose_is_not_a_solution():
    kind, _ = classify_kind("05 Risiko und Projektplanung.md", ".md",
                            _page("Vorlesung 5: Risiko", "Grenzen von Risikomatrizen: Auflösung und Rangfehler."), {}, None)
    assert kind != "solution"


def test_package_name_in_prose_is_not_an_exam():
    kind, _ = classify_kind("01 Gruenden.md", ".md",
                            _page("Vorlesung 1", "Quellenregister: exam_mastery/knowledge/subject/entrepreneurship.json"), {}, None)
    assert kind != "exam"


def test_real_solution_and_exam_titles_still_recognised():
    assert classify_kind("doc3.pdf", ".pdf", _page("Lösung zu Übungsblatt 3"), {}, None)[0] == "solution"
    assert classify_kind("x.pdf", ".pdf", _page("Musterlösung Aufgabe 2"), {}, None)[0] == "solution"
    assert classify_kind("x.pdf", ".pdf", _page("Klausur Wintersemester"), {}, None)[0] == "exam"
    assert classify_kind("exam_2023.pdf", ".pdf", _page("Questions"), {}, None)[0] == "exam"
    assert classify_kind("Loesungen_Blatt_1.pdf", ".pdf", _page(""), {}, None)[0] == "solution"
