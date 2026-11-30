# Mastery V1 – lokale Lernumgebung

> **Historical (2026-11-30):** superseded for planning by [`ROADMAP.md`](ROADMAP.md) and [`PRODUCT_CONTRACT.md`](PRODUCT_CONTRACT.md); kept as a record. Identifiers used in code (e.g. rule labels M1–M3) are unchanged.


Stand 2026-11-27 · Auftrag: Issue #49 · Architektur H-AB (deterministischer Evidenzkern, Vorlagen als Daten, kein
Laufzeit-Agent, kein Knowledge Tracing, kein eigener Scheduler, keine bezahlten Modellaufrufe).

Mastery V1 ist die kleinste vollständige Tageslernumgebung für **ein** anspruchsvolles KI/Mathe-Thema:
*Attention verstehen: vom Skalarprodukt zur gewichteten Information* (Scaled Dot-Product Attention, an Vaswani et
al. 2017 gebunden, synthetische Zahlen) mit zwei regelbasiert geprüften Übungsstrecken: *Attention* (Softmax-Gewichte,
Skalierung, Maskierung, Gradient; Hauptübung) und *Backpropagation* (Voraussetzung). Alles läuft offline auf dem
eigenen Rechner.

**Start:** im Checkout des Branches `integration/mastery-v1-20261127` `bin/mastery` ausführen; eine lokale `.venv`
(oder `$MASTERY_PYTHON`) muss die Engine-Abhängigkeiten enthalten.

## 1. Start mit einem Befehl

```sh
bin/mastery            # = bin/mastery start
```

`start` erstellt die Bibliothek, wenn sie fehlt oder veraltet ist (Inhalts-Hash über Einheit, Übungsstrecke und
Engine-Dateien), stellt sie unter **http://127.0.0.1:8765/** bereit (nur lokal, Python-Standardbibliothek) und öffnet
den Browser. Beenden mit Ctrl+C.

| Befehl | Wirkung |
|---|---|
| `bin/mastery start [--port N] [--no-open] [--rebuild]` | erstellen falls nötig, bereitstellen, Browser öffnen |
| `bin/mastery build [--force]` | Bibliothek erstellen/aktualisieren |
| `bin/mastery build --unit /pfad/einheit.json [--slug s] [--track ml/backprop-track]` | private Einheit hinzufügen |
| `bin/mastery status` | Zustand der Bibliothek und letzte Server-Sicherung (JSON) |
| `bin/mastery export [--out datei.json]` | vom Server empfangenen Lernstand als Sicherung schreiben |

Gleichwertig: `python -m exam_mastery.mastery …` aus dem Repository. Python: `$MASTERY_PYTHON`, sonst `.venv` des
Checkouts, sonst `python3` (benötigt die Engine-Abhängigkeiten inkl. Node-MathJax-Laufzeit für die PDFs).

**Bibliothek:** `~/Mastery` (oder `$MASTERY_HOME`). Mastery weigert sich, in das Engine-Repository oder das installierte
Paket zu schreiben. **Port:** Der Browser speichert den Lernstand pro Adresse. Ein anderer Port (`--port`) zeigt einen
anderen, meist leeren Lernstand; Wechsel über *Sicherung → exportieren/importieren*.

## 2a. Lernraum (ersetzt die Startseite, 2026-11-30)

`#start` heißt jetzt **Lernraum** (Route unverändert). Er ist durchgehend: kein Tagesziel, keine Quote, kein Zurücksetzen
um Mitternacht. Inhalt, alles aus dem Lernstand-Register (`mastery_ledger.js`) dieses Browsers:

- **Weiter, wo Sie aufgehört haben:** *alle* begonnenen, noch nicht ohne Hilfe gelösten Aufgaben (Übungsstrecke,
  Interaktiv, Motion-Szene ohne erreichten Auftrag), neueste zuerst. Die Liste hängt nicht von der Uhrzeit ab.
- **Beobachtete Lücken:** Kompetenzen im Zustand „begonnen“ oder „mit Hilfe gelöst“, mit dem letzten Versuch und der
  letzten Fehlerkategorie als Beobachtung.
- **Empfehlung je Lernmodus** mit „Warum?“ (Modus, Begründung, Regel, Engine-Regel) und immer sichtbarem „Selbst
  wählen“ (jede Aufgabe, Übungsstrecke, jedes Produkt). Modi: **Adaptiv** (Standard, Regeln `M1`–`M3` wie oben),
  **Freies Lernen** (`F0`: kein Vorschlag, nur Aufzeichnung), **Prüfungsvorbereitung** (`P1` fällige spätere Prüfung
  inkl. `RETEST_DUE`, `P2` noch nicht bearbeitete Transfer-/Kontrastaufgabe bzw. offene Übungsstrecke, `P3`
  Arbeitsbuch unter Prüfungsbedingungen – eine Probeklausur gibt es in der Einheit nicht; Kurse mit dem nächsten
  Prüfungstermin zuerst).
- **Prüfungen und Ziele:** je Kurs optional Prüfungstermin, Format, Ziel (`course.json` `goal`, bearbeitbar unter
  *Kurse*, `POST /api/courses/<slug>/goal`), angezeigt mit verbleibenden Tagen. Daraus folgt keine Tagesquote.
- **Anki:** fällig / überfällig / später aus dem freigegebenen Export (`anki_stats.py` liest `cards.queue/due/odue`
  und `col.crt` nur lesend; Stand des Exports), beschriftet als Planungsdaten, kein Kompetenznachweis.
- **Nachweise vorhanden/fehlend** je Kurs bzw. Einheit nach Stufen (geöffnet, Anki-Abruf, mit Hilfe, selbstständig,
  später selbstständig, Transfer, ungeprüfte Urteile); „fehlt“ nur bei Kompetenznachweisen.

Ansicht: Darstellung automatisch/hell/dunkel, **Fokus** (blendet Navigation und Nebenspalten aus), Sprunglink, beim
Routenwechsel Fokus auf die Überschrift und passender Seitentitel; Schriften lokal (`assets/fonts`, `mastery_fonts.css`).
Modus, Darstellung und Fokus liegen in `em-home-v1` (Teil der Sicherung, kein Nachweis). Tests:
`tests/test_mastery_study_space.py`.

## 2. Ablauf (Stand V1)

1. `bin/mastery` – die Startseite öffnet sich.
2. **Weiter, wo Sie aufgehört haben:** letzte Lernhandlung (Übungsstrecke oder Explorable) mit Direktlink.
3. **Nächster empfohlener Schritt** mit sichtbarer Regel:
   - `M1` – die Voraussetzung (Übungsstrecke) ist noch nicht in allen Kompetenzen ohne Hilfe gelöst → nächste Aufgabe
     laut `EMT.decide` (Engine-Regel R0, RA, RB, RC1/2, RD, RF, RP, RU … wird angezeigt);
   - `M2` – danach die nächste noch nicht bearbeitete Aufgabe im Explorable (Engine-Regel des Explorables oder
     `M2-Reihenfolge`);
   - `M3` – alles einmal bearbeitet → Wiederholung in Anki; Behalten zeigt erst ein späterer Abruf.
   Spätere Prüfaufgaben werden nie empfohlen oder gedrängt; sie stehen nur in der Liste **Fällige spätere Prüfungen
   (nur zur Information)** (OD-28).
4. **Lernen:** Lehrbuch (PDF), Interaktiv (Erklären → Vorhersage → Experiment → Üben), Arbeitsbuch (PDF).
5. **Üben mit Rückmeldung:** Übungsstrecke Backpropagation – Zahlen, Ausdrücke (Zufallsstellen-Identitätstest, kein
   symbolischer Beweis) und Rechenschritte werden regelbasiert geprüft; Fehlerkategorie, Hinweisleiter, durchgerechnete
   Beispiele; jede Empfehlung nennt ihre Regel und was unsicher bleibt.
6. **Geführtes Lernen (offline):** Unter jeder Aufgabe zeigt ein Panel die Voraussetzungen der Aufgabe. Passt eine
   Antwort zu einer fehlenden Voraussetzung (z. B. Ableitung der Sigmoidfunktion), bietet es eine Mini-Lektion an:
   Erklärung, Formel, durchgerechnetes Beispiel, eine regelbasiert geprüfte Kontrollfrage, dann zurück zur Aufgabe.
   Diese Hilfe zählt als Hilfe. Details und Leitplanken: `docs/TUTOR.md`.
   **Tutor:** bei jeder Aufgabe „Mit Claude/ChatGPT weiterdenken“ → „Brief kopieren“ (im Explorable nach einem eigenen
   Versuch); optional ein selbst betriebenes lokales Modell (nur `127.0.0.1`/`localhost`, standardmäßig aus). Der Brief beginnt
   mit der Kopiervorlage des R9-Tutorvertrags (`docs/research/workstreams/TUTOR_BEHAVIORAL_CONTRACT.md` §9, wörtlich;
   ein Test hält beide gleich), danach Aufgabe, eigene Versuche, genutzte Hinweise, Quellen und die eigene Frage. Bei
   Nachweisaufgaben (Rollen *similar*, *transfer*, *retest*) enthält er **keine Musterlösung** (CD-7). In Claude oder
   ChatGPT einfügen – erst dann verlässt der Inhalt den Rechner. Ein Tutor-Brief zählt als Hilfe (`tutor`-Ereignis);
   die Lösung zu sehen bleibt die Entscheidung des Lernenden und wird als Hilfe vermerkt (OD-10/11/12/30).
7. **Lernstand** (Herkunft jeder Zahl: `docs/LERNSTAND.md`): pro Kompetenz Zustand im Vokabular von `kc_status` (nie ein Prozentwert), Evidenzbasis
   (`kc_evidence_basis`: keine / nur Wiedererkennen / selbst erzeugt), Zahl der Versuche ohne und mit Hilfe, davon
   Freitext (unbewertet), Hilfen. „Mit Hilfe“ heißt Hinweis, Lösung oder Tutor zu dieser Aufgabe oder bis 20 Stunden
   davor zur selben Kompetenz (CD-9). Behalten wird nur aus selbstständigen richtigen Lösungen mit ≥ 20 Stunden Abstand
   abgeleitet. Freitext im Explorable ändert keinen Zustand.
8. **Anki:** `Anki.apkg` herunterladen, in Anki *Datei → Importieren*, Voreinstellungen lassen (Notizen und Notiztypen
   „aktualisieren, falls neuer“). Das Paket enthält keine Planungsdaten; Notizen werden über stabile GUIDs
   wiedererkannt, unveränderte Notizen behalten ihre Änderungszeit (CD-8), die Wiederholungshistorie bleibt erhalten.
   Die Startseite listet, welche Notizen die letzte Erstellung neu gestempelt hat (`anki_report.json`). Mastery plant
   keine Wiederholungen; das macht allein Anki (FSRS).

## 3. Wo was liegt

| Was | Wo |
|---|---|
| Produkte | `~/Mastery/units/<einheit>/` (`Lehrbuch.pdf`, `Arbeitsbuch.pdf`, `Anki.apkg`, `Interaktiv/index.html`, `tracks/…html`) |
| Bibliotheksbeschreibung (öffentlich) | `exam_mastery/mastery/library.json` im Repository |
| Private Einheiten | `~/Mastery/library-spec.local.json` (nie im Repository, nicht ausgeliefert) |
| Lernstand | Browser, localStorage von `http://127.0.0.1:8765`: `em-tutor-v1` (Übungsstrecke, Schlüssel `mastery|<track>`), `em-practice-v1` (Explorable, je Einheit und Aufgabenfassung), `em-motion-v1`, `em-learn-v2`; zusammengeführt im abgeleiteten Register `mastery-ledger-v1` (`docs/LERNSTAND.md`) |
| Anki-Statistik (optional) | `~/Mastery/anki-stats/latest.json`, nur nach Freigabe aus einem selbst erstellten Anki-Export |
| Server-Sicherung | `~/Mastery/state/latest.json` + `state/history/` (letzte 30); die Startseite sendet bei jedem Öffnen eine geprüfte Kopie |
| Sicherungsdatei | `bin/mastery export` → `~/Mastery/exports/`; oder Startseite → Sicherung → *Als Datei exportieren* |

Der Server liefert nur eine Positivliste von Dateien aus, nimmt nur `POST /api/state` an (JSON, ≤ 4 MB, Schema
`mastery-state-v1`, nur die beiden Speicherschlüssel), prüft Host und Origin (Schutz vor DNS-Rebinding und fremden
Seiten) und beantwortet keine CORS-Vorabanfragen.

## 4. Private Einheit hinzufügen

```sh
bin/mastery build --unit ~/Lernen/meine-einheit.json --slug meine-einheit --track ml/backprop-track
```

Die Einheit (Schema `em-experience-v1`) muss außerhalb des Repositorys liegen und wird nur nach `~/Mastery` gebaut.
`library.json` der Bibliothek enthält keinen Pfad. Keine Codeänderung nötig.

**Ganze Lehrveranstaltung importieren** (Ordner mit Folien, Übungen, Lösungen, Klausuren): App → **Kurse** oder
`bin/mastery import <Ordner>`. Inventar, Vollständigkeit, Kapitelplan, Authoring-Pakete und Bau je Kapitel:
siehe `docs/COURSE_IMPORT.md`.

## 5. Mini-Abnahme für den Owner (10 Schritte, ca. 15 Minuten)

1. `bin/mastery` ausführen. Erwartet: Bau ohne Fehler (beim ersten Mal einige Sekunden), Browser zeigt „Mastery“.
2. Startseite: „Noch nichts bearbeitet“; „Nächster empfohlener Schritt“ zeigt Regel `M1` · Engine-Regel `R0`.
3. Die vier Produkte und die Übungsstrecke anklicken: beide PDFs öffnen sich, `Anki.apkg` wird heruntergeladen,
   Interaktiv und Übungsstrecke laden.
4. Übungsstrecke: bei der ersten Aufgabe absichtlich `0,5` eingeben → Rückmeldung mit Regel; dann `0,24` → „Richtig“.
5. Weiter zur Hauptaufgabe, „Hinweis“ klicken, `delta_o*v1*fp1*x1` eingeben → richtig, aber Regel `RF` („mit Hilfe
   gelöst“), weiter zur ähnlichen Aufgabe ohne Hinweise.
6. Dort „Frage an den Tutor vorbereiten“ → „Tutor-Brief kopieren“ → in Claude oder ChatGPT einfügen. Prüfen: Regeln
   oben, Aufgabe, Ihre Versuche, *keine* Musterlösung.
7. Interaktiv: eine Übungsaufgabe unten frei beantworten, Hinweis und Musterlösung öffnen, dann die Seite neu laden.
   Erwartet: Versuch, Hinweis und „Musterlösung eingesehen“ sind wiederhergestellt.
8. Startseite → **Lernstand**: Sigmoid-Ableitung „ohne Hilfe gelöst (noch kein späterer Nachweis) / selbst erzeugte Lösung geprüft“,
   Kettenregel „mit Hilfe gelöst“, Explorable-Aufgabe als Freitext (unbewertet) gezählt; kein Prozentwert.
9. **Sicherung**: „Am lokalen Server gesichert“ erscheint; im Terminal `bin/mastery export` schreibt eine Datei.
10. `Anki.apkg` in ein **Test-Profil** von Anki importieren (Datei → Importieren, Voreinstellungen lassen); 16 Notizen
    im Stapel „Exam Mastery::Attention verstehen …“. Danach `bin/mastery build --force`: Startseite meldet
    „keine Notiz geändert“.

## 6. Ehrliche Grenzen

- **Lernwirkung: NOT_RUN.** Ob Mastery Lernen verbessert, ist nicht gemessen. Alle Zustände sind Näherungsanzeigen im
  Produkt (proximal indicators), keine Messung von Lernen.
- **Inhalt:** Die Attention-Einheit ist nicht unabhängig fachlich geprüft (`HUMAN_REVIEW_PENDING`); frühere Produkte
  bleiben `HUMAN_REJECTED`, bis ein Mensch sie neu bewertet.
- **Bewertung:** Freitext wird nicht bewertet. Regelbasiert geprüft werden nur die Übungsstrecke (Zahl, Ausdruck,
  Rechenschritte) und numerische Aufgaben mit `machine_check`; die Attention-Aufgaben haben keine.
- **Ein Lernender, ein Browser, ein Port.** Kein Konto, keine Synchronisation zwischen Geräten.
- **Nicht getestet:** Handy/Tablet (das Layout ist schmal nutzbar, aber ungeprüft), Screenreader im Detail, Import in
  die Anki-Desktop-App und AnkiMobile (automatisch geprüft nur mit der Anki-26.9.3-Python-Bibliothek gegen eine
  Wegwerf-Sammlung).
- **Tutor:** Voraussetzungen lehrt Mastery offline selbst (`docs/TUTOR.md`). Ein Live-Sprachmodell gibt es nur, wenn
  die lernende Person ein lokales Modell selbst einschaltet. Sonst kopiert Mastery einen Brief. Ob Claude/ChatGPT sich an den R9-Vertrag halten, ist nicht
  geprüft (`TUTOR_EVALUATION_PROTOCOL.md`, nicht gelaufen).
- Browserdaten können gelöscht werden; die Startseite sichert beim Öffnen an den lokalen Server, aber nur, wenn sie
  geöffnet wird.

## 7. Vergleich mit „gutes Lehrbuch + ChatGPT/Claude + Anki“

**Wo V1 heute besser ist**

- Ein Ort für Lesen, Üben, Tutor und Wiederholung derselben Einheit; Aufgaben, Karten und Erklärungen sind
  aufeinander abgestimmt und quellengebunden.
- Übungsaufgaben mit sofortiger, **deterministischer** Prüfung und benannten Fehlermustern statt einer
  Modelleinschätzung; jede Empfehlung zeigt ihre Regel.
- Ehrlicher Lernstand: Hilfe (Hinweis, Lösung, Tutor) wird mitgezählt und trennt „mit Hilfe“ von „selbstständig“;
  kein geschönter Prozentwert.
- Der Tutor bekommt einen strukturierten Kontext mit Verhaltensregeln und ohne Lösungsschlüssel bei
  Nachweisaufgaben – im freien Chat liefert das Modell sonst oft sofort die Lösung.
- Anki-Karten kommen fertig und lassen sich gefahrlos neu importieren (stabile IDs, Historie bleibt).

**Wo V1 (noch) nicht besser ist**

- Inhaltsbreite: eine Einheit statt eines ganzen Lehrbuchs; die Inhalte sind nicht unabhängig geprüft – ein
  etabliertes Lehrbuch ist fachlich verlässlicher.
- Freitext und Beweise bewertet V1 nicht; ein guter Chat-Tutor gibt dazu sofort (unverifiziertes) Feedback.
- Ein Sprach-Tutor ist nicht eingebaut. Offline gibt es nur die festen Voraussetzungs-Lektionen und Hinweise. Ein
  externes Modell braucht weiterhin einen Kopierschritt oder ein selbst betriebenes lokales Modell.
- Kein Nachweis, dass Lernende damit mehr lernen; die Baseline ist ebenfalls nicht gemessen.
- Ein Gerät, ein Browser; die Baseline funktioniert überall.

## 8. Technik und Tests

- Code: `exam_mastery/mastery/` (`__init__.py` Bau/Status/Export/Zustandsprüfung, `server.py`, `__main__.py`,
  `library.json`), `exam_mastery/templates/mastery_home.{js,css}`, `bin/mastery`. Entscheidungen kommen aus der
  getesteten Laufzeit `templates/em_tutor.js` (`EMT.decide`, `EMT.kcStatus`, `EMT.kcEvidenceBasis`, neu
  `EMT.assisted`, `EMT.portableBrief`).
- Explorable (`learning/interactive_reference.py`): Zustand in `em-practice-v1`, Export des Lernprotokolls weiterhin ohne
  Antworten; neues Hilfe-Ereignis `tutor_brief` (`learning/experience_evidence.py`).
- Wirtschaftsmodelle im Explorable (`learning/interactive_business.py`, Ansicht `templates/interactive_business.js`):
  `cap_table_round` (Gründer, Optionspool vor/nach dem Geld, 1–4 Runden, Verwässerung, 1x nicht-partizipierende
  Präferenz mit Wahl Präferenz/Wandlung; rechnet mit `labs/cap_table.py`), `unit_economics` (Deckungsbeitrag, LTV,
  LTV/CAC, CAC-Payback, Break-even; Churn 0 abgelehnt, negativer Deckungsbeitrag markiert), `liquidity_plan`
  (CCC = DSO + DIO − DPO, Kontostandspfad, erster Monat mit Lücke, Finanzierungsbedarf; rechnet mit
  `labs/models.cashflow`). Jede Variante hat eine vom Modell berechnete Vorhersagefrage mit Toleranz; angezeigte
  Werte werden mit exakter Bruchrechnung gegengeprüft. DIO geht nur in den CCC ein, nicht in den Zahlungspfad.
- `authored_case` für `case_reasoning`/`scenario_decision`: Entscheidungsgraph mit Autor-Rückmeldung je Option,
  Einstufung best/defensible/weak, Rubrik- und Kompetenz-/Fehlvorstellungsbezug; strikt geprüft (keine offenen
  oder unerreichbaren Knoten, azyklisch, mindestens ein Weg nur über best/defensible). Ereignisse `case_choice`
  (Übung) und `case_justification` (nur Länge, Text bleibt lokal, UNVERIFIED) im Export; der Selbstcheck wird nicht
  gespeichert. Kein Ereignis davon ist Kompetenznachweis. Fixture: `fixtures/experience_business_reference.json`;
  Tests: `tests/test_business_interactives.py`. Die Seite hat Farbtokens mit Dunkelmodus.
- Tests: `tests/test_mastery_v1_app.py` (Browser-Ende-zu-Ende, Server-Schutz, Repository-Sperre, Anki-Rundweg,
  private Einheit, R9-Kopiervorlage wörtlich).
