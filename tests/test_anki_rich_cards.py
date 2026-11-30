"""Rich Anki cards: third note type with progressive disclosure, new card kinds, per-kind lints, identity safety.

All Anki checks use throwaway collections in temporary directories; no learner collection is ever opened.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

try:
    from anki.collection import Collection, ImportAnkiPackageOptions, ImportAnkiPackageRequest
except ImportError:  # pragma: no cover - anki is part of the tested requirements
    Collection = None

from exam_mastery import anki_v2, figures_svg
from exam_mastery.common import ContractError

FIG = 'phasen-state-1'
FIGURE = figures_svg.render({'type': 'process', 'title': 'Phasen einer Gründung',
                             'steps': [['Idee'], ['Validierung'], ['Skalierung']]})

RICH = [
    {'key': 'rich/derivation', 'kind': 'derivation', 'front': 'Wie gelangt man vom Start zum Ziel?',
     'start': r'\(a^2 + 2ab + b^2\)', 'target': r'\((a+b)^2\)',
     'answer': r'Den gemischten Term \(2ab\) als \(ab + ba\) schreiben und zweimal ausklammern.',
     'reasoning': r'Jeder Summand der Summe wird mit jedem Summanden multipliziert; \(ab = ba\).',
     'formula': r'a^2 + ab + ba + b^2 = a(a+b) + b(a+b) = (a+b)^2',
     'depth': 'Dieselbe Idee liefert über den binomischen Lehrsatz alle höheren Potenzen.',
     'errors': [r'\((a+b)^2 = a^2 + b^2\): der gemischte Term fehlt.'],
     'links': [{'label': 'Lehrbuch, Abschnitt 1.2', 'href': 'obsidian://open?vault=Mastery&file=binom'}]},
    {'key': 'rich/prediction', 'kind': 'prediction', 'front': 'Steigt oder sinkt die Absatzmenge?',
     'setup': 'Ein Anbieter erhöht den Preis bei elastischer Nachfrage (Elastizität −2) um 10 %.',
     'answer': 'Sie sinkt um etwa 20 %.', 'reasoning': 'Elastizität mal Preisänderung: −2 · 10 % ≈ −20 %.'},
    {'key': 'rich/application', 'kind': 'application', 'front': 'Welche Kennzahl entscheidet über den Zeitpunkt der nächsten Runde?',
     'context': 'Ein Start-up hat 600 000 € auf dem Konto und verbrennt monatlich 50 000 €.',
     'answer': 'Die Runway von 12 Monaten.', 'reasoning': 'Runway = Liquidität / monatlicher Burn = 600 000 / 50 000.'},
    {'key': 'rich/mini-case', 'kind': 'mini_case', 'front': 'Welche Finanzierungsform passt am besten?',
     'situation': 'Ein Hardware-Start-up braucht 2 Mio. € für eine Fertigungslinie, hat noch keinen Umsatz und '
                  'möchte die Kontrolle behalten.',
     'answer': 'Venture Debt ergänzt um eine kleine Eigenkapitalrunde.',
     'reasoning': 'Fremdkapital verwässert nicht; ohne Umsatz braucht es aber einen Eigenkapitalpuffer.',
     'depth': 'Banken finanzieren ohne Cashflow kaum; Venture Debt setzt meist eine vorangegangene Runde voraus.'},
    {'key': 'rich/code-trace', 'kind': 'code_trace', 'front': 'Welchen Wert hat s nach der Schleife?',
     'code': 's = 0\nfor i in range(1, 4):\n    s += i * i', 'language': 'python',
     'answer': '14', 'reasoning': '1 + 4 + 9 = 14.'},
    {'key': 'rich/research', 'kind': 'research_recall', 'front': 'Was zeigten Roediger und Karpicke 2006 zum Testeffekt?',
     'answer': 'Abrufübung führt nach einer Woche zu besserem Behalten als wiederholtes Lesen.',
     'source_ids': ['lit/roediger-2006'], 'source': 'Roediger & Karpicke (2006), Psychological Science 17(3).'},
    {'key': 'rich/discrimination', 'kind': 'discrimination', 'front': 'Welche Entscheidungssituation liegt vor?',
     'options': ['Risiko', 'Ungewissheit'], 'context': 'Die möglichen Marktreaktionen sind bekannt, ihre Wahrscheinlichkeiten nicht.',
     'answer': 'Ungewissheit.', 'reasoning': 'Bei Risiko wären die Wahrscheinlichkeiten bekannt.'},
    {'key': 'rich/error-detection', 'kind': 'error_detection', 'front': 'Welcher Schritt ist falsch?',
     'flawed': r'\(\sqrt{a^2 + b^2} = a + b\) für alle positiven \(a, b\).',
     'answer': 'Die Wurzel ist nicht additiv.', 'reasoning': r'Gegenbeispiel \(a=3, b=4\): \(5 \neq 7\).'},
    {'key': 'rich/occlusion', 'kind': 'image_occlusion', 'front': 'Welche Phase fehlt in der Abbildung?',
     'figure': FIG, 'occlude': 'Validierung', 'answer': 'Validierung.',
     'reasoning': 'Vor dem Skalieren wird geprüft, ob Kundinnen das Problem wirklich haben.'},
    {'key': 'rich/visual-layout', 'kind': 'visual', 'layout': 'rich', 'front': 'Welche Phase folgt auf die Validierung?',
     'figure': FIG, 'answer': 'Die Skalierung.'},
]
BASIC = {'key': 'rich/basic', 'kind': 'concept', 'front': 'Was ist ein Cashflow?',
         'answer': 'Der Saldo der Zahlungen einer Periode.'}
DECK, COURSE, CHAPTER = 'Exam Mastery::Rich', 'rich-kurs', 'kapitel-1'


class RichLint(unittest.TestCase):
    def test_representative_cards_pass(self):
        for c in RICH + [BASIC]:
            self.assertEqual(anki_v2.card_lint(c), [], c['key'])

    def test_note_role_is_a_pure_function_of_kind_and_layout(self):
        self.assertEqual({anki_v2.note_role(c) for c in RICH}, {'rich'})
        self.assertEqual(anki_v2.note_role(BASIC), 'basic')
        self.assertEqual(anki_v2.note_role({'kind': 'cloze'}), 'cloze')
        self.assertEqual(anki_v2.note_role(dict(BASIC, reasoning='x')), 'basic')     # fields never switch the type

    def lint(self, base, **change):
        c = copy.deepcopy(next(x for x in RICH if x['key'] == base)); c.update(change)
        return ' | '.join(anki_v2.card_lint(c))

    def test_answer_leak(self):
        self.assertIn('answer leak', self.lint('rich/application', front='Welche Kennzahl, die Runway von 12 Monaten, zählt?'))
        self.assertIn('answer leak', self.lint('rich/application', context='Die Runway beträgt 12 Monate.'))
        self.assertIn('answer leak', self.lint('rich/code-trace', code='s = 14'))
        self.assertIn('answer leak', self.lint('rich/occlusion', front='Wo steht die Validierung in der Abbildung?'))
        # naming the right alternative is the retrieval act, not a leak
        self.assertNotIn('answer leak', self.lint('rich/prediction'))
        self.assertNotIn('answer leak', self.lint('rich/discrimination'))
        # basic cards keep their hard rules; a possible leak is only a warning there
        self.assertEqual(anki_v2.card_lint(dict(BASIC, answer='Ein Cashflow.')), [])
        self.assertTrue(anki_v2.card_warnings(dict(BASIC, answer='Ein Cashflow.')))

    def test_one_retrieval_demand(self):
        self.assertIn('one retrieval demand', self.lint('rich/application', front='Welche Kennzahl zählt? Und warum?'))
        self.assertIn('one retrieval demand', self.lint('rich/derivation', front='Formen Sie um. Begründen Sie jeden Schritt.'))
        self.assertIn('one retrieval demand', self.lint('rich/application', front='Nennen Sie a) die Kennzahl b) ihren Wert.'))
        self.assertNotIn('one retrieval demand', self.lint('rich/application', front='Welche Kennzahl, z. B. bei 3.5 % Zins, zählt?'))

    def test_kind_specific_requirements(self):
        self.assertIn('prediction requires setup', self.lint('rich/prediction', setup=''))
        self.assertIn('setup must be concrete', self.lint('rich/prediction', setup='Der Preis steigt.'))
        self.assertIn('derivation requires start', self.lint('rich/derivation', start=''))
        self.assertIn('derivation requires target', self.lint('rich/derivation', target=None))
        self.assertIn('situation needs at least 12 words', self.lint('rich/mini-case', situation='Ein Start-up braucht Geld.'))
        self.assertIn('mini_case front must ask one question', self.lint('rich/mini-case', front='Wählen Sie eine Finanzierung.'))
        self.assertIn('research_recall requires source_ids', self.lint('rich/research', source_ids=[]))
        self.assertIn('code_trace requires code', self.lint('rich/code-trace', code=''))
        self.assertIn('error_detection requires flawed', self.lint('rich/error-detection', flawed=''))
        self.assertIn('discrimination needs options', self.lint('rich/discrimination', options=None))
        self.assertIn('image_occlusion requires occlude', self.lint('rich/occlusion', occlude=''))
        self.assertIn('application needs a concrete context', self.lint('rich/application', context=''))
        self.assertIn('links need a label', self.lint('rich/derivation', links=[{'label': 'x', 'href': 'javascript:alert(1)'}]))

    def test_word_limits_are_soft_for_rich_cards(self):
        long_answer = 'Die Runway von 12 Monaten, ' + ' '.join(['weil die Liquidität reicht'] * 9) + '.'
        c = dict(RICH[2], answer=long_answer)
        self.assertEqual(anki_v2.card_lint(c), [])
        self.assertTrue(any('R2' in w for w in anki_v2.card_warnings(c)))
        self.assertIn('R2', ' '.join(anki_v2.card_lint(dict(c, answer=' '.join(['Wort'] * 95)))))
        # the basic note type keeps its hard limit
        self.assertIn('C2', ' '.join(anki_v2.card_lint(dict(BASIC, answer=long_answer))))

    def test_rich_fields_on_basic_cards_and_invalid_layouts_are_refused(self):
        self.assertIn('R0', ' '.join(anki_v2.card_lint(dict(BASIC, depth='mehr'))))
        self.assertIn('R0', ' '.join(anki_v2.card_lint(dict(RICH[0], layout='basic'))))


@unittest.skipIf(Collection is None, 'anki library not installed')
class RichDeck(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.root = Path(self.td.name)
        self.state = self.root / 'state'; self.state.mkdir()
        (self.root / 'learner').mkdir()
        self.learner = Collection(str(self.root / 'learner' / 'collection.anki2'))

    def tearDown(self):
        self.learner.close(); self.td.cleanup()

    def build(self, cards, out, state=None):
        return anki_v2.build_deck(cards, DECK, COURSE, CHAPTER, self.root / out, figures={FIG: FIGURE},
                                  state_dir=state or self.state)

    def import_(self, rep, **opts):
        return self.learner.import_anki_package(ImportAnkiPackageRequest(
            package_path=rep['package'], options=ImportAnkiPackageOptions(**opts)))

    def note(self, key):
        nid = next(n for n in self.learner.find_notes('') if self.learner.get_note(n)['Key'] == key)
        return self.learner.get_note(nid)

    def later_export(self, seconds):
        p = next(self.state.glob('.anki-v2-state-*.json')); st = json.loads(p.read_text())
        st['last_export'] += seconds; p.write_text(json.dumps(st))

    def test_rich_note_type_renders_with_progressive_disclosure(self):
        rep = self.build(RICH + [BASIC], 'v1'); self.import_(rep)
        self.assertEqual(rep['note_types'], [anki_v2.NOTETYPE_NAME[r] for r in ('basic', 'cloze', 'rich')])
        rich_id = anki_v2._id('em-notetype-v2', anki_v2.NOTETYPE_ID_SEED['rich'], n=6, signed=False)
        nt = self.learner.models.get(rich_id)
        self.assertIsNotNone(nt)                                                  # frozen identity
        self.assertEqual([f['name'] for f in nt['flds']], anki_v2.RICH_FIELDS)
        self.assertEqual(self.note('rich/basic').note_type()['id'],
                         anki_v2._id('em-notetype-v2', anki_v2.NOTETYPE_ID_SEED['basic'], n=6, signed=False))
        for c in RICH:
            card = self.note(c['key']).cards()[0]
            q, a = card.question().split('</style>')[-1], card.answer()
            self.assertIn(anki_v2.KIND_LABEL[c['kind']], q)
            self.assertNotIn(anki_v2._html(c['answer']), q, c['key'])            # the core answer is on the back only
            self.assertIn('aria-label="Kernantwort"', a)
        a = self.note('rich/derivation').cards()[0].answer()
        for summary in ('Vertiefung', 'Typische Fehler', 'Weiterführend'):
            self.assertIn(f'<summary>{summary}</summary>', a)
        self.assertLess(a.index('Kernantwort'), a.index('<details'))           # core answer before the optional parts
        self.assertIn(r'\[a^2 + ab + ba + b^2', a)                               # display math for MathJax
        self.assertIn('href="obsidian://open?vault=Mastery&amp;file=binom"', a)
        q = self.note('rich/derivation').cards()[0].question()
        self.assertIn('Ausgangspunkt', q); self.assertIn('Ziel', q)
        self.assertIn('<summary>Quellen</summary>', self.note('rich/research').cards()[0].answer())
        self.assertIn('language-python', self.note('rich/code-trace')['Context'])
        self.assertNotIn('<details', self.note('rich/basic').cards()[0].answer())   # basic template unchanged

    def test_image_occlusion_masks_the_label_on_the_front_only(self):
        rep = self.build(RICH, 'v1'); self.import_(rep)
        n = self.note('rich/occlusion')
        masked = [m for m in rep['media'] if '-verdeckt-' in m]
        self.assertEqual(len(masked), 1)
        self.assertIn(masked[0], n['Context']); self.assertNotIn(masked[0], n['Figure'])
        svg = (Path(self.learner.media.dir()) / masked[0]).read_text(encoding='utf-8')
        self.assertNotIn('>Validierung<', svg); self.assertIn('[ ? ]', svg); self.assertIn('>Skalierung<', svg)
        self.assertIn(f'em-{CHAPTER}-{anki_v2.slug(FIG)}.svg', n['Figure'])          # full figure on the back
        with self.assertRaises(ContractError):
            self.build([dict(RICH[8], occlude='Finanzierung')], 'bad', state=self.root / 'other')

    def test_reimport_keeps_reviews_and_personal_edits_of_unchanged_rich_notes(self):
        v1 = self.build(RICH, 'v1'); self.import_(v1)
        t1 = json.loads(next(self.state.glob('*.json')).read_text())['last_export']
        n = self.note('rich/prediction'); n['Depth'] = 'Meine eigene Notiz'; self.learner.update_note(n)
        self.learner.db.execute('update notes set mod=? where id=?', t1 + 100, n.id)
        cid = n.cards()[0].id
        self.learner.db.execute('update cards set type=2, queue=2, ivl=21, due=60 where id=?', cid)
        self.learner.db.execute('insert into revlog (id, cid, usn, ease, ivl, lastIvl, factor, time, type) '
                                'values (?, ?, -1, 3, 21, 9, 2500, 5000, 1)', (t1 + 100) * 1000, cid)
        cards_before = sorted(self.learner.db.list('select id from cards'))
        changed = copy.deepcopy(RICH)
        changed[0]['depth'] = 'Revidierte Vertiefung zum binomischen Lehrsatz.'
        self.later_export(1000)
        v2 = self.build(changed, 'v2'); self.import_(v2)
        self.assertEqual(v2['restamped'], ['rich/derivation'])
        self.assertEqual(self.note('rich/prediction')['Depth'], 'Meine eigene Notiz')
        self.assertIn('Revidierte Vertiefung', self.note('rich/derivation')['Depth'])
        self.assertEqual(sorted(self.learner.db.list('select id from cards')), cards_before)
        self.assertEqual(self.learner.db.scalar('select ivl from cards where id=?', cid), 21)
        self.assertEqual(self.learner.db.scalar('select count() from revlog where cid=?', cid), 1)

    def test_switching_the_note_type_of_an_exported_key_is_refused(self):
        self.build([BASIC], 'v1')
        moved = dict(BASIC, kind='application', context='Ein Start-up zahlt Löhne und erhält Kundengeld.')
        with self.assertRaisesRegex(ContractError, 'CARD_IDENTITY.*rich/basic: basic -> rich'):
            self.build([moved], 'v2')
        with self.assertRaisesRegex(ContractError, 'CARD_IDENTITY'):
            self.build([dict(BASIC, layout='rich')], 'v2')
        # states written before the rich note type existed only knew basic and cloze
        p = next(self.state.glob('*.json')); st = json.loads(p.read_text()); st.pop('roles'); p.write_text(json.dumps(st))
        with self.assertRaisesRegex(ContractError, 'legacy -> rich'):
            self.build([moved], 'v4')
        self.assertEqual(self.build([dict(BASIC, answer='Einzahlungen minus Auszahlungen.')], 'v5')['notes'], 1)

    def test_why_the_guard_exists_anki_skips_a_note_whose_type_changed(self):
        """Observed with anki 26.9.3: same GUID, other note type -> the note is reported as conflicting and
        not updated. Bypassing the guard (fresh state) therefore silently freezes the old content."""
        v1 = self.build([BASIC], 'v1'); self.import_(v1)
        cid = self.note('rich/basic').cards()[0].id
        self.learner.db.execute('update cards set type=2, queue=2, ivl=12, due=40 where id=?', cid)
        moved = dict(BASIC, kind='application', context='Ein Start-up zahlt Löhne und erhält Kundengeld.',
                     answer='Einzahlungen minus Auszahlungen.')
        v2 = self.build([moved], 'v2', state=self.root / 'fresh-state')
        log = self.import_(v2).log
        self.assertEqual(len(log.conflicting), 1)
        self.assertEqual(len(log.updated), 0)
        n = self.note('rich/basic')
        self.assertEqual(n.note_type()['name'], anki_v2.NOTETYPE_NAME['basic'])
        self.assertIn('Saldo der Zahlungen', n['Answer'])                     # new content never arrived
        self.assertEqual(self.learner.db.scalar('select ivl from cards where id=?', cid), 12)

    def test_preview_pages_render_both_sides_in_light_and_dark(self):
        rep = self.build(RICH, 'v1')
        pages = anki_v2.preview_html(rep['package'], self.root / 'preview', limit_keys={'rich/derivation'})
        self.assertEqual(len(pages), 4)
        back = (self.root / 'preview' / next(p for p in pages if '-a-dark' in p)).read_text(encoding='utf-8')
        self.assertIn('nightMode', back); self.assertIn('<details class="em-d">', back); self.assertIn('.em-d>summary', back)


class RichValidation(unittest.TestCase):
    def unit(self):
        u = {
            'schema': 'em-experience-v1', 'unit_id': 'cs/rich-demo', 'title': 'Rich Demo', 'source_mode': 'synthetic',
            'knowledge_modes': ['computational'],
            'sources': [{'id': 'synthetic/trace', 'kind': 'synthetic', 'locator': 'Synthetic reference'}],
            'claims': [{'id': 'synthetic/claim', 'text': 'Verified synthetic property', 'evidence_status': 'synthetic',
                        'source_refs': ['synthetic/trace']}],
            'competencies': [{'id': 'skill/trace', 'operation': 'trace', 'prerequisites': []}],
            'teaching': [{'id': 'teaching/explain', 'content': 'A precise independent explanation.',
                          'competency_ids': ['skill/trace'], 'claim_ids': ['synthetic/claim']}],
            'assessments': [{'id': 'task/solve', 'prompt': 'Derive the correct result.',
                             'solution': 'Apply the invariant, then verify the result.',
                             'rubric': [{'criterion': 'Correct argument', 'points': 2}],
                             'attempt_before_reveal': True, 'competency_ids': ['skill/trace']}],
            'cards': [{'key': 'trace/why', 'kind': 'concept', 'front': 'Why must the index increase?',
                       'answer': 'Because the candidate interval becomes strictly shorter.', 'competency_ids': ['skill/trace']}],
            'interactions': [], 'interaction_not_applicable_reason': 'This unit tests only the Anki exporter.',
        }
        u['sources'].append({'id': 'lit/roediger-2006', 'kind': 'synthetic', 'locator': 'Synthetic study reference'})
        card = dict(RICH[5], competency_ids=['skill/trace']); card.pop('source')
        u['cards'].append(card)
        return u

    def test_research_recall_must_cite_a_unit_source(self):
        from exam_mastery.learning import experience as ex
        u = self.unit()
        self.assertTrue(ex.validate(u)['valid'], ex.validate(u)['errors'])
        u['cards'][1]['source_ids'] = ['lit/invented']
        self.assertIn("cards.rich/research.source_ids: unknown reference 'lit/invented'", ex.validate(u)['errors'])

    def test_soft_word_limit_surfaces_as_validation_warning(self):
        from exam_mastery.learning import experience as ex
        u = self.unit()
        u['cards'][1]['answer'] = 'Abrufübung führt nach einer Woche zu besserem Behalten, ' + ' '.join(['auch bei Texten'] * 12) + '.'
        r = ex.validate(u)
        self.assertTrue(r['valid'], r['errors'])
        self.assertTrue(any(w.startswith('cards.rich/research: R2') for w in r['warnings']))

    def test_research_source_reaches_the_card(self):
        try:
            import anki  # noqa: F401
        except ImportError:
            self.skipTest('anki library not installed')
        from exam_mastery.learning import experience_anki as bridge
        with tempfile.TemporaryDirectory() as td:
            bridge.publish(self.unit(), td)
            col = Collection(str(Path(td) / 'readback.anki2'))
            try:
                col.import_anki_package(ImportAnkiPackageRequest(package_path=str(Path(td) / 'Anki.apkg'),
                                                                 options=ImportAnkiPackageOptions()))
                n = next(col.get_note(i) for i in col.find_notes('') if col.get_note(i)['Key'] == 'rich/research')
                self.assertIn('Synthetic study reference', n['Sources'])
            finally:
                col.close()


if __name__ == '__main__':
    unittest.main()
