"""Reading and writing ParallelPassages-MACULA.xml, and the conversion from and to the old format.

In memory a passage is {"id": int, "rows": [row]} and a row
{"ref", "text", "scores": {token id: 1|2}, "breaks": {token id: 1|2}, "check": [codes]}.
A token without a score has no match.
"""
import os
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

from texts import NT_BOOKS, parse_ref

CHECKS = {
    "length": "The old scores did not have the same number of words as the text; they may be shifted.",
    "unmatched": "A scored word of the old text could not be linked to one word here.",
    "partial": "A partial score was copied to every part of a Hebrew word; it may belong to one part only.",
}


def is_nt(ref):
    return ref[:3] in NT_BOOKS


# ---- old format -------------------------------------------------------------

def read_old(path):
    """[[(attribute, digits, reference)]]"""
    out = []
    for p in ET.parse(path).getroot().iter("Passage"):
        rows = []
        for v in p.iter("Verse"):
            (attr, digits), = v.attrib.items()
            rows.append((attr, digits, v.text.strip()))
        out.append(rows)
    return out


def text_of(attr, rows):
    if attr == "GRK":
        return "UBSGNT5"
    return "LXX" if any(a == "GRK" for a, _, _ in rows) else "MACULA"


def slots(texts, text, ref, digits):
    """Which old unit each digit scores: a list of (unit text, ids) or None per digit, and whether
    it is certain. The Greek NT rows also count the words of a section heading that follows a verse
    (UBSGNT, with its parallel references); those digits have no word here."""
    verses = texts.old_units(text, ref)
    flat = [u for v in verses for u in v]
    extra = len(digits) - len(flat)
    if extra == 0:
        return flat, True
    if extra > 1 and flat and text == "UBSGNT5":
        ends, n = [], 0
        for v, units in zip(parse_ref(ref), verses):
            n += len(units)
            if v in texts.before_heading:
                ends.append(n)
        if len(ends) > 1:                     # several headings: only sure if one place has no scores
            ends = [e for e in ends if set(digits[e:e + extra]) == {"0"}]
        if len(ends) == 1:
            e = ends[0]
            return flat[:e] + [None] * extra + flat[e:], True
    return (flat + [None] * extra)[:len(digits)], False


def convert_row(texts, attr, digits, ref, rows):
    text = text_of(attr, rows)
    where, sure = slots(texts, text, ref, digits)
    scores, breaks, check, seen = {}, {}, set(), {}
    if not sure:
        check.add("length")
    for i, (d, unit) in enumerate(zip(digits, where)):
        score, brk = int(d) % 3, int(d) // 3
        if unit is None:
            if score and not sure:
                check.add("unmatched")
            continue
        label, ids = unit
        if not ids:
            if score and re.search(r"\w", label) and not re.fullmatch(r"[\u05e1\u05e4]", label):   # samekh, pe
                check.add("unmatched")
            if brk and i + 1 < len(where) and where[i + 1] and where[i + 1][1]:
                breaks[where[i + 1][1][0]] = brk
            continue
        for id_ in ids:
            if seen.setdefault(id_, score) != score:
                check.add("unmatched")
                score = max(score, seen[id_])
            if score:
                scores[id_] = score
        if brk:
            breaks[ids[0]] = brk
        if text == "MACULA" and score == 1 and len(ids) > 1:
            check.add("partial")
    if text == "MACULA":                       # Hebrew words no old score reached
        if any(t["id"] not in seen for u in texts.units(text, ref) for t in u):
            check.add("unmatched")
    return {"ref": ref, "text": text, "scores": scores, "breaks": breaks, "check": sorted(check)}


def convert(texts, old):
    return [{"id": n, "rows": [convert_row(texts, a, d, r, rows) for a, d, r in rows]}
            for n, rows in enumerate(old, 1)]


def old_digits(texts, row, original=None):
    """The digits of a row in the old division. `original` is the row's digits in the original file:
    whatever has not been edited since keeps its original digit. Where the parts of an old word now
    differ, the word becomes a partial match."""
    def digit(ids):
        s = {row["scores"].get(i, 0) for i in ids}
        return (s.pop() if len(s) == 1 else 1) if s else 0

    if original:
        attr, digits, ref, rows = original
        where, _ = slots(texts, row["text"], ref, digits)
        before = convert_row(texts, attr, digits, ref, rows)
        if (before["scores"], before["breaks"]) == (row["scores"], row["breaks"]):
            return digits
        flat = [u for v in texts.old_units(row["text"], ref) for u in v]
        if [u for u in where if u] == flat:
            out = []
            for d, u in zip(digits, where):
                ids = u[1] if u else []
                same = all(before["scores"].get(i) == row["scores"].get(i) for i in ids)
                s = int(d) % 3 if same else digit(ids)
                same = not ids or before["breaks"].get(ids[0]) == row["breaks"].get(ids[0])
                b = int(d) // 3 if same else row["breaks"].get(ids[0], 0)
                out.append(str(s + 3 * b))
            return "".join(out)
    out = []
    for verse in texts.old_units(row["text"], row["ref"]):
        for _, ids in verse:
            out.append(str(digit(ids) + 3 * (row["breaks"].get(ids[0], 0) if ids else 0)))
    return "".join(out)


def write_old(texts, passages, original, path):
    """Export to the old format. Returns the ids of the passages left out (fewer than two verses)."""
    lines, skipped = ['<?xml version="1.0" encoding="utf-8"?>', "<Passages>"], []
    for p in passages:
        if len(p["rows"]) < 2:
            skipped.append(p["id"])
            continue
        old = list(original[p["id"] - 1]) if p["id"] <= len(original) else []
        left = list(old)
        lines.append("  <Passage>")
        for row in p["rows"]:
            match = next((o for o in left if o[2] == row["ref"] and text_of(o[0], old) == row["text"]), None)
            if match:
                left.remove(match)
            digits = old_digits(texts, row, (*match, old) if match else None)
            attr = "GRK" if is_nt(row["ref"]) else "HEB"
            lines.append(f'    <Verse {attr}="{digits}">{row["ref"]}</Verse>')
        lines.append("  </Passage>")
    lines.append("</Passages>")
    _write(path, "\r\n".join(lines))
    return skipped


# ---- new format -------------------------------------------------------------

def _write(path, content):
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_new(passages, path):
    lines = ['<?xml version="1.0" encoding="utf-8"?>', '<Passages Version="2">']
    for p in passages:
        lines.append(f'  <Passage Id="{p["id"]}">')
        for r in p["rows"]:
            check = f' Check="{" ".join(r["check"])}"' if r["check"] else ""
            lines.append(f'    <Verse Ref={quoteattr(r["ref"])} Text="{r["text"]}"{check}>')
            for tag, field, value in (("Full", "scores", 2), ("Partial", "scores", 1),
                                      ("NewLine", "breaks", 1), ("NewParagraph", "breaks", 2)):
                ids = sorted(i for i, x in r[field].items() if x == value)
                if ids:
                    lines.append(f"      <{tag}>{' '.join(ids)}</{tag}>")
            lines.append("    </Verse>")
        lines.append("  </Passage>")
    lines.append("</Passages>")
    _write(path, "\r\n".join(lines) + "\r\n")


def read_new(path):
    out = []
    for p in ET.parse(path).getroot().iter("Passage"):
        rows = []
        for v in p.iter("Verse"):
            row = {"ref": v.get("Ref"), "text": v.get("Text"), "scores": {}, "breaks": {},
                   "check": (v.get("Check") or "").split()}
            for tag, field, value in (("Full", "scores", 2), ("Partial", "scores", 1),
                                      ("NewLine", "breaks", 1), ("NewParagraph", "breaks", 2)):
                for i in (v.findtext(tag) or "").split():
                    row[field][i] = value
            rows.append(row)
        out.append({"id": int(p.get("Id")), "rows": rows})
    return out
