# Paratext Parallel Passages Database 

Shield: [![CC BY-SA 4.0][cc-by-sa-shield]][cc-by-sa]

This work is licensed under a
[Creative Commons Attribution-ShareAlike 4.0 International License][cc-by-sa].

[![CC BY-SA 4.0][cc-by-sa-image]][cc-by-sa]

[cc-by-sa]: http://creativecommons.org/licenses/by-sa/4.0/
[cc-by-sa-image]: https://licensebuttons.net/l/by-sa/4.0/88x31.png
[cc-by-sa-shield]: https://img.shields.io/badge/License-CC%20BY--SA%204.0-lightgrey.svg

(UBS Parallel Passage Database, © 2023 United Bible Societies.)

This is a database with parallel passages in the Old and New Testament including OT quotes in the NT. The passages have been analyzed in detail and include numberings marking the words that have a more or less exact match in the other passage(s), including those that have a partial match. This database is the main underlying resource for the Parallel Passages tool in Paratext.

The database is available in two formats:

| File | Hebrew scores | Status |
|---|---|---|
| `ParallelPassages-MACULA.xml` | per morpheme, by MACULA id | The current version, in which the scores have been reviewed and corrected |
| `ParallelPassages.xml` | per word, by position | The original version, kept unchanged |

In both formats, a word (or morpheme) has a full match, a partial match or no match. In cases where there are more than two passages, a word is marked as a full match if that match is found in **at least** one of the other passages.

Which text is compared depends on the passage:

- **Within the Old Testament:** the Hebrew text.
- **Within the New Testament:** the Greek text (UBSGNT5).
- **Old Testament quoted in the New Testament:** the Greek text (UBSGNT5) for the New Testament, and the Greek translation of the Hebrew text, the Septuagint (LXX), for the Old Testament. The scores then apply to the LXX words, not the Hebrew.

## The MACULA format (`ParallelPassages-MACULA.xml`)

This is a passage within the Old Testament:

```xml
<Passage Id="1">
  <Verse Ref="GEN 1:27" Text="MACULA">
    <Full>o010010270101 o010010270111 o010010270112 o010010270121 o010010270131 o010010270132</Full>
  </Verse>
  <Verse Ref="GEN 5:2" Text="MACULA">
    <Full>o010050020011 o010050020021 o010050020022 o010050020031 o010050020032</Full>
  </Verse>
</Passage>
```

The same two verses, quoted in the New Testament (two of the four verses are shown):

```xml
<Passage Id="2">
  <Verse Ref="GEN 1:27" Text="LXX">
    <Full>00100102700024 00100102700026 00100102700028 00100102700030 00100102700032</Full>
    <NewLine>00100102700014 00100102700024</NewLine>
  </Verse>
  ...
  <Verse Ref="MRK 10:6" Text="UBSGNT5">
    <Full>04101000600002 04101000600006 04101000600010 04101000600012 04101000600014 04101000600016 04101000600018</Full>
    <Partial>04101000600008</Partial>
    <NewLine>04101000600010</NewLine>
  </Verse>
</Passage>
```

- `Id` is the number of the passage. Passages taken over from the original version are numbered by their position in `ParallelPassages.xml`.
- `Ref` is the reference. Old Testament references follow the Hebrew verse numbering, also when the text is the LXX.
- `Text` is the text that the ids belong to:
  - `MACULA`: the Hebrew text, by morpheme. The ids are the `xml:id` values of [MACULA Hebrew](https://github.com/Clear-Bible/macula-hebrew). In `o010010270112`, `01` is the book, `001` the chapter, `027` the verse, `011` the word and `2` the morpheme.
  - `LXX`: the Septuagint, by word.
  - `UBSGNT5`: the Greek New Testament, by word.
- The ids of the LXX and UBSGNT5 are MARBLE word ids: three digits each for the book, chapter and verse, and five for the word, normally in steps of two (`00002` is the first word). LXX ids follow the verse numbering of the LXX, which can differ from `Ref`.
- `Full` lists the words or morphemes with a full match, `Partial` those with a partial match. Whatever is not listed has no match.
- `NewLine` lists the words that suggest the insertion of a new line before them, and `NewParagraph` those that suggest two. This is purely for presentation purposes and is not in any intentional way based on the published source texts.
- `Check`, if present on a verse, says why its scores still need to be reviewed.

Because the Hebrew is scored by morpheme, a prefix can have a different score from the word it is attached to, and words joined by a maqqef are scored separately.

## The original format (`ParallelPassages.xml`)

These are the same passages in the original format. `HEB` marks a verse from the Old Testament, `GRK` one from the New Testament. In the second passage, the `HEB` numbers apply to the LXX words.

```xml
<Passage>
  <Verse HEB="000000002222">GEN 1:27</Verse>
  <Verse HEB="22200000000">GEN 5:2</Verse>
</Passage>
<Passage>
  <Verse HEB="0000003000052222">GEN 1:27</Verse>
  <Verse HEB="222223003000003000">GEN 5:2</Verse>
  <Verse GRK="0000300012252222">MAT 19:4</Verse>
  <Verse GRK="202152222">MRK 10:6</Verse>
</Passage>
```

Every number represents a Hebrew or Greek word, in the order of the text. In this format words are defined as units separated by a space or hard return. For the Hebrew text (BHS) this means that:

- Two words that are written together, like in בְּרֵאשִׁית, are considered a single word.
- Words that are joined by a maqqef are considered a single unit as well.
- The section markers ס and פ, which follow some verses, are counted as words.

In the New Testament, the words of a section heading that follows a verse are often counted too, so there can be more numbers than words in the verse.

This is what the numbers symbolize:

-	0: this word has no match in the other text
-	1: this word has a partial match in the other text
-	2: this word has a full match in the other text

The numbers 3-5 are equivalent to 0-2 but suggest the insertion of a new line. The numbers 6-8 are equivalent to 0-2 but suggest the insertion of two new lines. This is purely for presentation purposes and is not in any intentional way based on the published source texts.

## Differences between the two versions

- The scores in the MACULA version were converted from the original and then reviewed, so they are not always the same.
- Scores for section markers and section headings are not included in the MACULA version.
- Eight verses that are not in the main text of the UBSGNT5 are not included in the MACULA version: MAT 18:11; MAT 23:14; MRK 7:16; MRK 9:44; MRK 9:46; MRK 11:26; MRK 15:28; LUK 23:17.

## Editor

The `editor` folder contains the tool that is used to edit the MACULA version. It can also export that version to the original format. See [editor/README.md](editor/README.md).
