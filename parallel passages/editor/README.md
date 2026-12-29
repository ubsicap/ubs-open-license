# Parallel Passages Editor

A local web app for editing `ParallelPassages-MACULA.xml`. Python 3 only, no packages to install.

1. Once: copy `config.example.json` to `config.local.json` and set the paths to the texts.
2. `python server.py`, then open http://localhost:8798.

Every change is saved at once. The first change after a start puts a copy of the file in `backups/`.

## Files

| File | |
|---|---|
| `ParallelPassages.xml` | The original, in the old word division. The editor reads it but never writes it. |
| `ParallelPassages-MACULA.xml` | The file being edited. |
| `ParallelPassages-old-format.xml` | Written by "Export old format": the current state in the old format. |

## Format of ParallelPassages-MACULA.xml

```xml
<Passage Id="1">
  <Verse Ref="GEN 5:2" Text="MACULA" Check="partial">
    <Full>o010050020011 …</Full>
    <Partial>…</Partial>
    <NewLine>…</NewLine>
  </Verse>
</Passage>
```

- `Text` is the text that is compared, and decides the kind of id:
  - `MACULA`: Hebrew, by morpheme, with the `xml:id` of macula-hebrew. Passages within the Old Testament.
  - `LXX`: Septuagint, by word, with MARBLE ids **in the verse numbering of the LXX**. The Old Testament verses of
    passages that also have New Testament verses. `Ref` keeps the Hebrew numbering.
  - `UBSGNT5`: Greek New Testament, by word, with MARBLE ids.
- `Full` and `Partial` list the matching ids. An id that is not listed has no match.
- `NewLine` and `NewParagraph` list the ids that start a new line, or follow a blank line. Layout only.
- `Check` lists what is still to be reviewed after the conversion:
  - `partial`: a partial score of an old Hebrew word was copied to all its morphemes.
  - `length`: the old score had more or fewer digits than the text has words, so it may be shifted.
  - `unmatched`: a scored word (often a ketiv) could not be linked to one word here.

## The old format

One digit per word: 0–2 is the match, +3 a new line, +6 a blank line. "Word" means what stands between two spaces,
so a maqqef group is one word and the section markers ס and פ are words. The New Testament rows also count the words
of a UBS section heading that follows the verse.

In the export, everything that has not been edited keeps its original digit. Where the morphemes of an old word now
have different scores, the word becomes a partial match (1).

## Scripts

- `convert.py` made `ParallelPassages-MACULA.xml` from the original; it refuses to overwrite it.
- `test_editor.py` runs the tests on a temporary copy.
