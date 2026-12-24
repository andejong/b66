import hashlib
import unittest

from b66 import guides
from tests.support import GUIDE


class ParseTests(unittest.TestCase):
    def test_settings_and_lead(self):
        guide = guides.parse(GUIDE, "departure")
        self.assertEqual((guide.title, guide.kind, guide.font, guide.next), ("Departure", "checklist", "10", "arrival"))
        self.assertEqual(guide.lead, "Lead one. Lead two.")

    def test_defaults(self):
        guide = guides.parse("# T\n## S\n- x\n", "t")
        self.assertEqual((guide.kind, guide.next, guide.font), ("checklist", None, "10.5"))

    def test_items_marks_and_small_print(self):
        section = guides.parse(GUIDE, "departure").sections[0]
        first, second, bullet = section.items
        self.assertEqual((first.text, first.refs, first.detail), ("First item", [("", 17), ("", 18)], ["small one", "small two"]))
        self.assertTrue(first.tick)
        self.assertTrue(second.optional)
        self.assertEqual(second.text, "Second item")
        self.assertFalse(bullet.tick)

    def test_notes_with_references(self):
        note = guides.parse(GUIDE, "departure").sections[0].notes[0]
        self.assertEqual((note.text, note.refs), ("A note", [("", 142)]))

    def test_fields_stay_in_text(self):
        info = guides.parse(GUIDE, "departure").sections[1]
        self.assertEqual(info.items[0].text, "Height {=height:4} m and ____ kg")
        self.assertEqual(guides.split_marks("a {=x} {p. 5} {optional}"), ("a {=x}", [("", 5)], True))
        self.assertEqual(guides.split_marks("a {=x|3,5} {p. 5} {optional}"), ("a {=x|3,5}", [("", 5)], True))

    def test_calc_stays_in_text(self):
        line = "{=a} and {~b:4} leave {calc =a - ~b + 7.5}"
        guide = guides.parse(f"# T\n## S\n* {line}\n", "t")
        self.assertEqual(guide.sections[0].items[0].text, line)

    def test_calc_errors(self):
        for line in ("{calc =a}", "{=a} {calc ~a}", "{=a} {calc =a * 2}", "{=a} {calc =a -}", "{=a} {calc =a", "{=a} {calc }"):
            with self.assertRaises(SystemExit, msg=line):
                guides.parse(f"# T\n## S\n* {line}\n", "t")

    def test_position_mark(self):
        guide = guides.parse("# T\n## S\n* Tank {p. 3} {@ 5.1 1.7 0.7}\n* Elsewhere\n", "t")
        tank, other = guide.sections[0].items
        self.assertEqual((tank.text, tank.refs, tank.at, other.at), ("Tank", [("", 3)], (5.1, 1.7, 0.7), None))
        plain = guides.parse("# T\n## S\n* Tank {p. 3}\n", "t").sections[0].items[0]
        self.assertEqual(tank.id, plain.id)
        for line in ("* x {@ 1 2}", "* x {@ a b c}", "* x {@ 1 2 3} {@ 4 5 6}"):
            with self.assertRaises(SystemExit, msg=line):
                guides.parse(f"# T\n## S\n{line}\n", "t")

    def test_search_words_mark(self):
        guide = guides.parse("# T\n## S\n* Tank {p. 3} {@ 5 1 0.7} {find watertank|draaigreep}\n* Other\n", "t")
        tank, other = guide.sections[0].items
        self.assertEqual((tank.text, tank.find, other.find), ("Tank", ["watertank", "draaigreep"], None))
        self.assertEqual(tank.id, guides.parse("# T\n## S\n* Tank {p. 3}\n", "t").sections[0].items[0].id)
        for line in ("* x {find }", "* x {find a} {find b}"):
            with self.assertRaises(SystemExit, msg=line):
                guides.parse(f"# T\n## S\n{line}\n", "t")

    def test_sections_flags_numbers_columns(self):
        first, info = guides.parse(GUIDE, "departure").sections
        self.assertEqual((first.number, first.column, first.wide, first.info), (1, 0, False, False))
        self.assertEqual((info.title, info.number, info.column, info.wide, info.info), ("1. Info box", None, 1, True, True))

    def test_column_flag_places_a_section(self):
        guide = guides.parse("# T\n## A\n---\n## B\n## C {info} {column 1}\n", "t")
        self.assertEqual([(s.title, s.column) for s in guide.sections], [("A", 0), ("B", 1), ("C", 0)])

    def test_comments_ignored(self):
        guide = guides.parse("<!-- x\n- y -->\n# T\n## S\n- a\n", "t")
        self.assertEqual(len(guide.sections[0].items), 1)

    def test_errors(self):
        for text in ("# A\n# B\n", "- x\n", "# A\n- x\n", "# A\n@bogus 1\n", "# A\n## S\nplain\n", "# A\n## S {bogus}\n",
                     "# A\n## S {column 0}\n", "# A\n@kind poster\n", "# A\n@kind reference\n## S\n- x {~y}\n", ""):
            with self.assertRaises(SystemExit, msg=text):
                guides.parse(text, "t")


class IdTests(unittest.TestCase):
    def test_item_id_definition(self):
        expected = hashlib.sha1("hello world".encode()).hexdigest()[:10]
        self.assertEqual(guides.derive_id("Hello   World {p. 4} {optional}"), expected)

    def test_stable_under_reordering_and_insertion(self):
        a = guides.parse("# T\n## S\n- one\n- two\n", "t")
        b = guides.parse("# T\n## S\n- new\n- two\n- one\n", "t")
        ids = {i.text: i.id for i in a.sections[0].items}
        self.assertEqual(ids["one"], {i.text: i.id for i in b.sections[0].items}["one"])
        self.assertEqual(ids["two"], {i.text: i.id for i in b.sections[0].items}["two"])
        self.assertEqual(a.sections[0].id, b.sections[0].id)

    def test_duplicates(self):
        guide = guides.parse("# T\n## S\n- same\n- Same {p. 1}\n- same\n", "t")
        base = guides.derive_id("same")
        self.assertEqual([i.id for i in guide.sections[0].items], [base, base + "-2", base + "-3"])

    def test_section_flags_do_not_change_id(self):
        guide = guides.parse("# T\n## S {wide}\n", "t")
        self.assertEqual(guide.sections[0].id, guides.derive_id("S"))


class CiteAndHintTests(unittest.TestCase):
    def test_cite_marks(self):
        item = guides.parse("# T\n## S\n- Weight {gegevens p. 12} {p. 3} {gegevens p. 13}\n", "t").sections[0].items[0]
        self.assertEqual(item.text, "Weight")
        self.assertEqual(item.refs, [("gegevens", 12), ("", 3), ("gegevens", 13)])
        self.assertEqual(item.id, guides.derive_id("Weight"))

    def test_field_hints_parse(self):
        line = "{=a|2,75} {=b:8|ca. 3.040} {~c|x} {calc =a + =b - ~c}"
        item = guides.parse(f"# T\n## S\n* {line}\n", "t").sections[0].items[0]
        self.assertEqual(item.text, line)

    def test_hint_does_not_change_the_id(self):
        plain = guides.derive_id("Hoogte {=height_m} m")
        self.assertEqual(guides.derive_id("Hoogte {=height_m|2,75} m"), plain)
        self.assertEqual(guides.derive_id("Hoogte {=height_m:8|ca. 3} m"), guides.derive_id("Hoogte {=height_m:8} m"))
        self.assertNotEqual(guides.derive_id("Hoogte {=height_m:8} m"), plain)
