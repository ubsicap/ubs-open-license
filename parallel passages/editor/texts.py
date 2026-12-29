"""The texts the scores refer to.

MACULA   Hebrew, by morpheme (macula-hebrew.tsv); ids such as o010010010011
LXX      Septuagint (MARBLE's LXXM), by word; 14-digit MARBLE ids in LXX verse numbering
UBSGNT5  Greek New Testament (MARBLE), by word; 14-digit MARBLE ids

A verse is a list of units (what stands between two spaces); a unit is a list of
tokens {id, text, after, lemma, gloss}. Scores belong to tokens.

old_units() gives the division of the OLD file: the MARBLE texts split on spaces, in which the
Hebrew counts a maqqef group as one word and the section markers samekh and pe as words.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NT_BOOKS = ("MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB "
            "JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split()


class RefError(ValueError):
    pass


def load_config():
    path = HERE / "config.local.json"
    if not path.exists():
        raise SystemExit(f"Copy config.example.json to {path} and set the paths.")
    return json.loads(path.read_text(encoding="utf-8"))


def parse_ref(ref):
    """'MRK 1:32,34' or 'GEN 1:1-3' -> list of single-verse references."""
    m = re.fullmatch(r"([0-9A-Z]{3}) (\d+):(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)", ref)
    if not m:
        raise RefError(f"“{ref}” is not a reference like GEN 1:27, GEN 1:27-28 or MRK 1:32,34.")
    out = []
    for part in m[3].split(","):
        a, _, z = part.partition("-")
        a, z = int(a), int(z or a)
        if z < a or z - a > 200:
            raise RefError(f"“{ref}” has an invalid verse range.")
        out += [f"{m[1]} {m[2]}:{n}" for n in range(a, z + 1)]
    return out


def _verse_lines(folder):
    """(reference, raw text) for every verse of a folder of MARBLE files."""
    for path in sorted(Path(folder).iterdir()):
        if path.suffix.upper() not in (".HTX", ".SFM"):
            continue
        book = chapter = None
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("\\id"):
                book = line.split()[1][:3]
            elif line.startswith("\\c "):
                chapter = line.split()[1]
            elif line.startswith("\\v "):
                m = re.match(r"\\v (\d+) ?(.*)", line)
                if m:
                    # an omitted verse can be followed by the next one on the same line
                    text = m[2]
                    verse = m[1]
                    while True:
                        n = re.search(r"\\v (\d+) ?", text)
                        yield f"{book} {chapter}:{verse}", text[:n.start()] if n else text
                        if not n:
                            break
                        verse, text = n[1], text[n.end():]


def _split_units(raw):
    """Split a verse on spaces. Each unit: [text, [(anchor id, lemma, anchored text)]]. An anchor that
    contains a space belongs to both units."""
    units, anchor, lemma = [], None, ""
    new = True
    for piece in re.split(r"(<[^>]*>)", raw):
        if piece.startswith("<"):
            if piece.startswith("<a "):
                m = re.search(r'name="(\d{14})"', piece)
                anchor = m[1] if m else None
                m = re.search(r"LEM:([^|\"]*)", piece)
                lemma = m[1] if m else ""
            elif piece == "</a>":
                anchor = None
            continue
        for bit in re.findall(r"\s+|\S+", re.sub(r"[⟦⟧]|\\\S+ ?", "", piece)):
            if bit.isspace():
                new = True
                continue
            if new:
                units.append(["", []])
                new = False
            units[-1][0] += bit
            if anchor:
                parts = units[-1][1]
                if parts and parts[-1][0] == anchor:
                    parts[-1][2] += bit
                else:
                    parts.append([anchor, lemma, bit])
    return units


class Texts:
    def __init__(self, config=None):
        c = config or load_config()
        morphemes = self._load_macula(c["macula_tsv"])
        self.token = {t["id"]: t for _, _, t in morphemes}
        self.marble_to_macula = defaultdict(list)
        with open(c["macula_marble_map"], encoding="utf-8") as f:
            next(f)
            for line in f:
                a, b = line.rstrip("\n").split("\t")[:2]
                for m in re.findall(r"\d{14}", b):
                    self.marble_to_macula[m] += re.findall(r"[a-z]\d{12}\w*", a)
        # The Hebrew files wrap phrases in [ ]; these are not part of the text.
        self.hebrew_raw = {r: re.sub(r"[\[\]]", "", x) for r, x in _verse_lines(c["hebrew_dir"])}
        self.macula = self._group_macula(morphemes)
        self.greek_raw = dict(_verse_lines(c["greek_dir"]))
        # verses followed by a section heading: the next verse opens with a section anchor
        order = list(self.greek_raw)
        self.before_heading = {a for a, b in zip(order, order[1:])
                               if re.match(r"\W*<a [^>]*section=", self.greek_raw[b])}
        self.lxx_raw = dict(_verse_lines(c["lxx_dir"]))
        self.versification = json.loads(Path(c["versification"]).read_text(encoding="utf-8"))

    @staticmethod
    def _load_macula(path):
        """All morphemes in order, as (verse, word reference, token)."""
        out = []
        with open(path, encoding="utf-8") as f:
            col = {n: i for i, n in enumerate(next(f).rstrip("\n").split("\t"))}
            I, R, T, A, L, G = (col[n] for n in ("xml:id", "ref", "text", "after", "lemma", "gloss"))
            for line in f:
                x = line.rstrip("\n").split("\t")
                if x[T].strip():               # else an article absorbed by a preposition: no text of its own
                    out.append((x[R].split("!")[0], x[R], {"id": x[I], "text": x[T], "after": x[A],
                                                           "lemma": x[L], "gloss": x[G]}))
        return out

    def _group_macula(self, morphemes):
        """{verse: units}. MACULA lacks the space or maqqef between some words (most of the Decalogue, and
        some 700 other places); it is then taken from the MARBLE Hebrew."""
        verses = defaultdict(list)
        anchors = defaultdict(list)
        for m, ids in self.marble_to_macula.items():
            for i in ids:
                anchors[i].append(m)
        new = True
        for n, (verse, word, t) in enumerate(morphemes):
            following = morphemes[n + 1] if n + 1 < len(morphemes) else (None, None, None)
            if not t["after"] and following[0] == verse and following[1] != word:
                t["after"] = self._separator(verse, anchors[t["id"]], anchors[following[2]["id"]])
            if new or not verses[verse]:
                verses[verse].append([])
            verses[verse][-1].append(t)
            new = t["after"] != "" and "\u05be" not in t["after"]
            t["after"] = t["after"].strip(" ")
        return dict(verses)

    def _separator(self, verse, left, right):
        """What MARBLE has after a word: maqqef, paseq or a space."""
        raw = self.hebrew_raw.get(verse, "")
        for m in left:
            found = re.search(rf'<a name="{m}"[^>]*>([^<]*)</a>([^<]*)', raw)
            if found:
                mark = found[1] if m in right else found[2]      # one name can hold both words
                if "\u05be" in mark:
                    return "\u05be"
                if "\u05c0" in mark:
                    return "\u05c0"
        return " "

    def lxx_ref(self, ref):
        x = self.versification.get(ref, {}).get("lxx")
        if not x:
            return ref
        book = "DAN" if x[0] == "DAG" else x[0]          # Greek Daniel has its own code in the table
        return f"{book} {x[1]}:{x[2]}"

    def _marble_units(self, raw):
        out = []
        for text, parts in _split_units(raw):
            tokens, pos = [], 0
            for i, (id_, lemma, bit) in enumerate(parts):
                start = text.find(bit, pos)
                before = text[pos:start] if i == 0 else ""
                end = start + len(bit)
                following = text.find(parts[i + 1][2], end) if i + 1 < len(parts) else len(text)
                tokens.append({"id": id_, "text": before + bit, "after": text[end:following],
                               "lemma": lemma, "gloss": ""})
                pos = following
            out.append(tokens or [{"id": "", "text": text, "after": "", "lemma": "", "gloss": ""}])
        return out

    def units(self, text, ref):
        """The units of a (range) reference as the editor shows them."""
        out = []
        for v in parse_ref(ref):
            if text == "MACULA":
                if v not in self.macula:
                    raise RefError(f"{v} is not in MACULA (Hebrew verse numbers are used).")
                out += self.macula[v]
            elif text == "LXX":
                g = self.lxx_ref(v)
                if g not in self.lxx_raw:
                    raise RefError(f"{v} (LXX {g}) is not in the Septuagint text.")
                out += self._marble_units(self.lxx_raw[g])
            elif text == "UBSGNT5":
                if v not in self.greek_raw:
                    raise RefError(f"{v} is not in the Greek text.")
                out += self._marble_units(self.greek_raw[v])
            else:
                raise RefError(f"Unknown text {text}.")
        return out

    def old_units(self, text, ref):
        """Per verse, the units of the old division: [(text, [token ids])]."""
        out = []
        for v in parse_ref(ref):
            if text == "MACULA":
                units = []
                for t, parts in _split_units(self.hebrew_raw.get(v, "")):
                    ids = []
                    for p in parts:
                        for i in self.marble_to_macula.get(p[0], []):
                            if i in self.token and i not in ids:
                                ids.append(i)
                    units.append((t, ids))
            else:
                raw = self.lxx_raw.get(self.lxx_ref(v), "") if text == "LXX" else self.greek_raw.get(v, "")
                units = [(t, [p[0] for p in parts]) for t, parts in _split_units(raw)]
            out.append(units)
        return out
