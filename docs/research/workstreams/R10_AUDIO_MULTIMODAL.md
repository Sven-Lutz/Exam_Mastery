# R10 – Audio und multimodales Lernen (gezielte Erweiterung)

Stand 30.11.2026. Gezielte Erweiterung, kein neues Forschungsprogramm. Sie beantwortet nur Fragen, die konkrete
Entscheidungen der Audio-Modalität ändern. Die Audio-Modalität selbst setzt ein anderer Stream um: deterministische
Formate (Vorschau, Recap mit Abrufpausen, Fehlvorstellungs-Review, mündliche Prüfungssimulation) und TTS-Backends
`none`, `macos_say`, `piper` und `command`.

Dateien:
- [`r10/r10_evidence.json`](r10/r10_evidence.json): 46 Einträge, ausgeschlossene Treffer und Suchprotokoll.
- [`r10/r10_policies.json`](r10/r10_policies.json): 11 Policies mit Sicherheitsgrad und tragenden bzw. begrenzenden Quellen-IDs.

Autor und Prüfer sind derselbe einzelne Agent. `independent_review` ist `pending`. Es gibt keine eigene
Lernwirksamkeitsprüfung (`learning_evaluation: NOT_RUN`).

## 1. Methode und Zugang

- **Suche:** known-item-Verifikation über Crossref, OpenAlex, Semantic Scholar und Europe PMC sowie gezielte Websuche (S01–S08).
- **NotebookLM:** ausschließlich offizielle Google-Seiten (support.google.com, blog.google, docs.cloud.google.com).
- **TTS:** GitHub-API, Hugging-Face-Modellkarten und der Text der Apple-Lizenz.
- **Zugangsstufen:**
  - Die meisten Studien sind nur über das **Abstract** gelesen.
  - Ginns 2005, Hew 2009, McKinney 2009, Wong 2012, Hoogerheide 2016, Craig & Schroeder 2017, Mayer & Pilegard 2014 und Singh & Alexander 2022 sind nur **Metadaten**. Verlage blenden ihre Abstracts aus.
  - **Teilvolltext** liegt vor bei PAIGE (arXiv-HTML), den Google-Dokumentationen und §2F der macOS-Lizenz.
  - Zusammenfassungen durch das Fetch-Werkzeug sind als solche markiert.
- **Korrektur der Aufgabenstellung:** Singh & Alexander (2022) ist ein Review, keine Meta-Analyse. Die Meta-Analyse zu Hören vs. Lesen ist Clinton-Lisell (2022).
- **Ausgeschlossen:** eine angebliche „Stanford-Studie 2025“ (+22 %, NotebookLM-Podcasts). Sie wurde nur auf einem Blog gefunden; eine Primärquelle ist nicht auffindbar.

## 2. Befunde nach den sechs Evidenzkategorien

### Robust (EMPIRICAL_STRONG)

Für Audio selbst ist **nichts** robust belegt. Robust ist nur, was übertragen wird: Abrufübung mit Feedback
(KB `retrieval_practice`). Daraus folgen Abrufpausen, die Übertragung auf Audio selbst ist aber indirekt.

### Kontextabhängig (EMPIRICAL_CONDITIONAL)

- **Hören vs. Lesen** (`clintonlisell2022listening`: 46 Studien, N = 4.687):
  - Insgesamt kein verlässlicher Unterschied (g = 0.07).
  - Lesen ist im Vorteil, wenn es selbstbestimmt ist (g = 0.13) und bei inferenziellem Verstehen (g = 0.36).
  - Bei wörtlichem Verstehen besteht kein Unterschied (g = −0.01).
  - Einzelstudien zeigen ein schlechteres Behalten nach dem Hören: `daniel2010podcast` (Podcast < Text bei einer Primärquelle) und `varaosousa2013mindwandering` (am meisten Mind Wandering, am schlechtesten erinnert).
- **Podcasts in der Hochschullehre:** Es fehlt eine Meta-Analyse.
  - `welker2025cap` (g ≈ 0.82) betrifft „Content Acquisition Podcasts“. Das sind *visuelle* Kurzmultimedia im K-12-Bereich, also kein Beleg für reines Audio.
  - KI-Podcast vs. Lehrbuch (`do2025paige`, N = 180, Sofort-MC-Test): Ein generalisierter KI-Podcast war in keinem Fach besser als der Text. Ein personalisierter Podcast war nur in Philosophie besser.
  - Podcasts wurden attraktiver bewertet. Gefallen ist nicht Lernen.
- **Eingestreuter Abruf** (`szpunar2013interpolated`, `jing2016interpolated`): Bei Videovorlesungen verbessern Zwischentests das Lernen und die Integration, auch gegenüber einer Restudy-Kontrolle mit gleicher Zeit. Für reines Audio ist das indirekt.
- **Segmentierung** (`rey2019segmenting`: 56 Untersuchungen):
  - Kleine bis mittlere Effekte auf Behalten und Transfer, auch bei Systemsteuerung.
  - Die Lernzeit steigt.
- **Modalitätseffekt** (`wang2016modality`: 91 Studien):
  - Klein (d ≈ 0.24/0.25).
  - Er gilt vor allem bei Systemtempo und kurzem Material.
- **Umkehrungen des Modalitätseffekts:**
  - Bei langem gesprochenem Text (`leahy2011transient`).
  - Bei lernergesteuerter einstündiger Lektion mit Studierenden (`tabbers2004modality`).
- **Mündliches Erklären** (`lachner2018oral`, `lachner2021writing`):
  - Mündlich fördert es Elaboration und Transfer, schriftlich die Organisation.
  - Der kumulierte Effekt ist klein (g = 0.29/0.22) und durch die Modalität moderiert (mündlich > schriftlich).
- **Produktionseffekt** (`macleod2010production`, `fawcett2023production`):
  - Within-subject robust; between-subject nur beim Wiedererkennen von Wortlisten.
  - Er trägt daher keine Verstehensbehauptung.
- **Stimme:**
  - Moderne TTS unterscheidet sich kaum von einer menschlichen Stimme (`craig2019tts`).
  - Die Stimmqualität beeinflusst Vertrauen, nicht Lernen (`chiou2020voice`).
  - Der alte Voice-Effekt (`mayer2003voice`) beruhte auf TTS von 2003.
  - Prosodie und Enthusiasmus wirken möglicherweise (`liew2020enthusiasm`).
  - Nicht-Signifikanz ist kein Äquivalenznachweis.

### Theorie (THEORETICAL_MODEL)

- **Transient-Information-Effekt:** Flüchtige gesprochene Information belastet das Arbeitsgedächtnis. Das stützt R10-POL-05: Herleitungen, Beweise und Formeln nicht vorlesen.
- **Fachabhängigkeit:** Sie ist nur theoretisch und indirekt begründet (`roy2017eproofs`: audiokommentierte Beweise ohne Vorteil). Eine Studie Audio vs. Text für Hochschulmathematik wurde nicht gefunden.

### Praxisreferenz (PRACTICE_REFERENCE)

NotebookLM / Gemini Notebook, laut offiziellen Seiten vom 30.11.2026:

- **Audio Overviews:**
  - Formate Deep Dive (Standard, zwei Hosts), Brief (eine Stimme, < 2 min), Critique und Debate.
  - Länge Shorter, Default oder Longer; Longer nur auf Englisch.
  - 80+ Sprachen, Fokus-Prompt, Download.
- **Interaktiver Modus** („Join“, Fragen per Stimme): nur Englisch.
- **Weitere Funktionen:** Video Overviews, Mind Maps, Flashcards/Quizzes, Reports/Study Guides, Chat-Einstellung „Learning Guide“, quellengebundener Chat mit In-line-Zitaten.
- **APIs:**
  - Die Podcast API ist seit 20.05.2026 **deprecated**; Google nimmt keine neuen Kunden auf.
  - Die Audio-Overview-API gibt es nur als Preview (v1alpha) im Enterprise-Produkt.
  - Preise sind nicht dokumentiert.
- **Namen:** NotebookLM Enterprise → Gemini Notebook Enterprise → Gemini Notebook for business (12.11.2026).
- **Lernwirkung:** Wirksamkeitsbehauptungen im Google-Blog nennen keinen Beleg. Eine begutachtete Lernstudie zu Audio Overviews wurde nicht gefunden.

TTS-Optionen sind ebenfalls Praxisreferenz; siehe §4.

### Designhypothese (DESIGN_HYPOTHESIS)

- Segmentlänge ca. 5 min.
- Antwortpause 8 s und Erklärpause 60 s.
- Kontextmodi für Fahren und Gehen.
- Zwei-Host-Formate nur mit Abrufpausen.
- Personalisierung nach Interesse.
- Mündliche Prüfungssimulation als Gesamtformat.

All das ist plausibel abgeleitet, aber nicht geprüft.

### Verworfen (REJECTED)

- **Audio nach „auditivem Lerntyp“** (LS-R1). Die PAIGE-Personalisierung enthielt den „learning style“ konfundiert und stützt das nicht.
- **Hörzeit als Lernfortschritt.**
- **`edge-tts`** und andere inoffizielle Online-TTS.
- **NotebookLM Podcast API als Backend.**
- **Vorgelesene Herleitungen.**

## 3. Produktentscheidungen (Policies)

| ID | Entscheidung | Kategorie / Sicherheit | Begründung (Quellen-IDs) |
|---|---|---|---|
| R10-POL-01 | Audio ergänzt dieselbe Einheit (Vorschau, Recap, Review); kein Ersatz für ein Kapitel | EMPIRICAL_CONDITIONAL / moderate | clintonlisell2022listening, daniel2010podcast, tabbers2004modality, varaosousa2013mindwandering, do2025paige |
| R10-POL-02 | **Nie-Evidenz:** Abspielen, Dauer, Position und Gefallen sind *consumed content*; gesprochene Antworten bleiben unverifiziert | DESIGN_HYPOTHESIS / normative | Produktvertrag „Evidence levels“; carpenter2013fluency, daniel2010podcast |
| R10-POL-03 | Nach jedem Segment eine Abruffrage, stille Antwortpause, danach die Musterantwort | EMPIRICAL_CONDITIONAL / moderate | szpunar2013interpolated, jing2016interpolated, chan2018potentiation; begrenzt durch menon2025reflection |
| R10-POL-04 | Kurze Segmente, Kapitelmarken, Pause/Zurück/Tempo, persistente Position | EMPIRICAL_CONDITIONAL / moderate | rey2019segmenting, wang2016modality, leahy2011transient |
| R10-POL-05 | Formel-, Beweis-, Code- und Diagramm-Segmente werden nicht vorgelesen, sondern mit Locator auf Text/Visualisierung verwiesen | THEORETICAL_MODEL / low | leahy2011transient, tabbers2004modality, roy2017eproofs |
| R10-POL-06 | Fahrmodus nur Recap ohne Antwortpausen; Gehen/Pendeln für Wiederholung; Erstlernen am Schreibtisch | DESIGN_HYPOTHESIS / low | horrey2006cellphone, alyahya2011walking (Sicherheits-/Gangoutcomes, kein Lernen) |
| R10-POL-07 | Mündliche Prüfungssimulation: Frage → laut erklären → Erwartungshorizont → schriftliche Gliederung; Selbstabgleich unverifiziert | EMPIRICAL_CONDITIONAL / low | lachner2018oral, lachner2021writing; begrenzt durch macleod2010production, fawcett2023production |
| R10-POL-08 | TTS nur lokal und lizenzgeprüft (siehe §4); menschliche Stimme nicht nötig | PRACTICE_REFERENCE / normative | craig2019tts, chiou2020voice, apple2024macos_sla_voices, ohfvoice2026piper1gpl, piper2026voice_thorsten |
| R10-POL-09 | Formate priorisiert: Recap mit Abruf, Fehlvorstellungs-Review, Prüfungssimulation, kurze Vorschau; Zwei-Host/Debatte nur als Hypothese mit Abrufpausen | DESIGN_HYPOTHESIS / low | szpunar2013interpolated, carpenter2013fluency, do2025paige, pashler2008 |
| R10-POL-10 | NotebookLM als **Benchmark-Baseline**, nicht als Backend; nur mit offenem Material (z. B. OpenStax); verzögerte unassistierte Endpunkte; Version/Datum protokollieren | PRACTICE_REFERENCE / normative | google2026help_audiooverview, google2026help_geminibook, gcloud2026_enterprise_overview |
| R10-POL-11 | Jede Episode hat Transkript, Kapitelmarken und Locators; Mitlesen optional; Regeneration nur bei geändertem Content-Hash | DESIGN_HYPOTHESIS / normative | clintonlisell2022listening („both audio and written options are needed“), clintonlisell2023readwhilelisten |

## 4. TTS-Optionen (MacBook Air M3, 8 GB, Deutsch, offline)

| Option | Lizenz (geprüft) | Deutsch | Entscheidung |
|---|---|---|---|
| `macos_say` (Systemstimmen) | macOS-Sequoia-SLA §2F: „personal, non-commercial use“; keine Veröffentlichung oder Weitergabe „in a … public sharing or commercial context“ | ja (Systemstimmen) | zulässig für private Nutzung; erzeugtes Audio nie committen, teilen oder veröffentlichen. Die Tahoe-Lizenz ist nicht gelesen. |
| `piper` (OHF-Voice/piper1-gpl) | Engine GPL-3.0 (Repo aktiv); Vorgänger rhasspy/piper MIT, **archiviert** (Lizenzwechsel). Stimmen: keine Projektlizenz, die Lizenz hängt an der MODEL_CARD-Kette | `de_DE-thorsten-medium`: CC0-Datensatz, feinjustiert von der CC0-Basis `nl_BE-rdh`, braucht Piper ≥ 1.5 | **Standard für Deutsch**, als externer Prozess. `thorsten-high` erbt die lessac-Beschränkung (Forschung, nicht kommerziell); andere Stimmen erst nach Kettenprüfung. |
| Kokoro-82M | Apache-2.0 | **nein** (8 Sprachen ohne Deutsch) | nicht für deutsche Inhalte |
| espeak-ng | GPL-3.0 | ja (formantbasiert) | nur Phonemisierer oder Notfall |
| Coqui TTS (Fork idiap) | Code MPL-2.0; Modelllizenzen ungeprüft | ungeprüft | nicht empfohlen ohne Modellprüfung; RAM ungemessen |
| KittenTTS | Apache-2.0 | ungeprüft | beobachten |
| `edge-tts` | GitHub: NOASSERTION; inoffizieller Online-Endpunkt | – | **ausgeschlossen** (fragil, Datenabfluss) |
| NotebookLM Podcast-/Audio-Overview-API | proprietär; deprecated bzw. Preview/Enterprise | – | **ausgeschlossen** (Upload, Kosten, Abkündigung) |

Fachbegriffe werden über ein Aussprache-Lexikon im Skript behandelt. Für keine Option gibt es eine Klangprobe oder
einen RAM-Messwert auf dem Zielgerät; das bleibt eine Lücke.

## 5. Widersprüche und Unsicherheit

- **Podcast vs. Lesen:** `daniel2010podcast` zeigt einen Nachteil des Podcasts. Die Richtung von `mckinney2009itunes` ist ungelesen. Clinton-Lisell zeigt insgesamt keinen Unterschied, aber Moderatoren.
- **Modalität:** Der klassische Modalitätseffekt und seine Umkehrungen widersprechen sich nicht. Die Bedingungen trennen sie: Tempo, Länge, Lernersteuerung.
- **Stimme:** Mayer 2003 (menschlich besser) und Craig & Schroeder 2019 (moderne TTS gleichwertig) widersprechen sich, erklärbar durch den TTS-Fortschritt.
- **Lernzeit:** In `rey2019segmenting` steigt die Lernzeit. Ein Teil des Effekts kann Mehrzeit sein.
- **PAIGE:** Die Autor*innen sind bei Google. Personalisierung ist multikomponentig, getestet wurde nur sofort.

## 6. Offene Lücken

- Keine Hochschul-Podcast-Meta-Analyse.
- Keine Studie zu Abrufpausen in reinem Audio.
- Keine Erwachsenen-Lernstudie zu Hören beim Gehen oder Pendeln.
- Keine begutachtete NotebookLM-Lernstudie; das JMIR-RCT-Protokoll 2025 ist nicht gelesen.
- Keine Audio-Studie zu Hochschulmathematik.
- Neuere neuronale TTS-Studien (2023–2026) sind nicht gelesen.
- Kein verzögertes Transferoutcome in den gelesenen Audio-Studien.
- Reinwein 2012, Lachner 2020 und Davis 2019 sind wegen API-Rate-Limits nicht verifiziert.
- Klang- und RAM-Messung der TTS-Optionen fehlt.
