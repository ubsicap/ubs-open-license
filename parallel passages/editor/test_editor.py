"""python test_editor.py   (works on a temporary copy; needs the texts of config.local.json)"""
import copy
import os
import shutil
import tempfile
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="pp-test-"))
os.environ["PP_DATA_DIR"] = str(TMP)

import server  # noqa: E402
import store  # noqa: E402
from texts import RefError, Texts, parse_ref  # noqa: E402

TEXTS = Texts()
OLD = store.read_old(DATA / "ParallelPassages.xml")
CONVERTED = store.convert(TEXTS, OLD)


class Conversion(unittest.TestCase):
    def test_new_format_round_trip(self):
        store.write_new(CONVERTED, TMP / "x.xml")
        self.assertEqual(store.read_new(TMP / "x.xml"), CONVERTED)

    def test_unedited_export_is_identical(self):
        self.assertEqual(store.write_old(TEXTS, CONVERTED, OLD, TMP / "old.xml"), [])
        norm = lambda p: p.read_bytes().replace(b"\r\n", b"\n").strip()
        self.assertEqual(norm(TMP / "old.xml"), norm(DATA / "ParallelPassages.xml"))

    def test_scores_survive_without_the_original(self):
        """Clean rows give the same digits when computed from the morphemes alone, but for words
        that have no counterpart (section markers, ketiv, headings), which become 0."""
        for old, new in zip(OLD, CONVERTED):
            for (attr, digits, ref), row in zip(old, new["rows"]):
                if {"length", "unmatched"} & set(row["check"]):
                    continue
                where, _ = store.slots(TEXTS, row["text"], ref, digits)
                want = [int(d) % 3 for d, u in zip(digits, where) if u and u[1]]
                got = store.old_digits(TEXTS, row)
                units = [u for v in TEXTS.old_units(row["text"], ref) for u in v]
                self.assertEqual([int(d) % 3 for d, u in zip(got, units) if u[1]], want, ref)

    def test_all_ids_are_shown(self):
        for p in CONVERTED:
            for r in p["rows"]:
                ids = {t["id"] for u in TEXTS.units(r["text"], r["ref"]) for t in u}
                self.assertLessEqual(set(r["scores"]) | set(r["breaks"]), ids, r["ref"])

    def test_text_is_shown_completely(self):
        """Splitting a Greek verse into tokens loses no characters."""
        for ref in ("MAT 1:1", "LUK 11:10", "MAT 10:33", "MRK 11:32"):
            shown = "".join(t["text"] + t["after"] for u in TEXTS.units("UBSGNT5", ref) for t in u)
            self.assertEqual(shown, "".join(u[0] for v in TEXTS.old_units("UBSGNT5", ref) for u in v))

    def test_words_are_separated(self):
        """MACULA lacks the space between some words, e.g. in the Decalogue."""
        shown = lambda ref: ["".join(t["text"] + t["after"] for t in u) for u in TEXTS.units("MACULA", ref)]
        self.assertEqual([len(shown(r)) for r in ("EXO 20:6", "DEU 5:10")], [6, 6])
        self.assertIn("\u05be", "".join(shown("DEU 5:13")))        # a missing maqqef
        for verse, units in TEXTS.macula.items():                 # a unit holds several words only with maqqef
            for u in units:
                for a, b in zip(u, u[1:]):
                    self.assertTrue(a["after"] or a["id"][:11] == b["id"][:11], verse)

    def test_references(self):
        self.assertEqual(parse_ref("LUK 6:27-28,35"), ["LUK 6:27", "LUK 6:28", "LUK 6:35"])
        for bad in ("GEN 1", "gen 1:1", "GEN 1:5-2", "GEN 1:1; 2"):
            self.assertRaises(RefError, parse_ref, bad)


class Editing(unittest.TestCase):
    def setUp(self):
        shutil.copy2(DATA / "ParallelPassages.xml", TMP)
        store.write_new(CONVERTED, server.MASTER)
        self.ed = server.Editor(TEXTS)

    def edit(self, id_, change):
        rows = copy.deepcopy(self.ed.passages[self.ed.position(id_)]["rows"])
        base = [r["ref"] for r in rows]
        change(rows)
        return self.ed.save(id_, rows, base)

    def test_morpheme_edit_becomes_partial_in_old_format(self):
        first = "o010050020021"                                   # the "and" of "and female", GEN 5:2
        self.edit(1, lambda rows: rows[1]["scores"].pop(first))
        self.assertNotIn(first, store.read_new(server.MASTER)[0]["rows"][1]["scores"])
        self.ed.export()
        new = store.read_old(server.EXPORT)
        self.assertEqual(new[0][1][1], "21200000000")
        self.assertEqual(new[1:], OLD[1:])
        self.assertEqual(self.ed.undo(), "edit of passage 1")
        self.assertEqual(store.read_new(server.MASTER), CONVERTED)

    def test_new_move_delete(self):
        id_ = self.ed.new_passage(["gen 10:2", "1CH 1:5"], 3)
        self.assertEqual((id_, self.ed.position(id_)), (2194, 3))
        self.ed.move(id_, -1)
        self.assertEqual(self.ed.position(id_), 2)
        self.ed.delete(id_)
        self.assertEqual(self.ed.passages, CONVERTED)

    def test_refusals(self):
        with self.assertRaises(server.EditError):                 # Hebrew and New Testament together
            self.edit(1, lambda rows: rows.append({"ref": "MAT 19:4", "text": "UBSGNT5"}))
        with self.assertRaises(server.EditError):
            self.edit(1, lambda rows: rows[0]["scores"].update(o999=2))
        with self.assertRaises(server.EditError):
            self.ed.save(1, [], ["GEN 1:1"])
        os.utime(server.MASTER, ns=(1, 1))
        with self.assertRaises(server.EditError):                 # changed outside the editor
            self.ed.delete(1)
        self.assertEqual(self.ed.passages, CONVERTED)

    def test_every_passage_can_be_opened_and_saved(self):
        for p in self.ed.passages:
            self.assertFalse([r for r in self.ed.view(p)["rows"] if "error" in r], p["id"])
            self.assertEqual(self.ed.clean_rows(p["rows"]), p["rows"])


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
