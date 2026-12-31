# Bible Routes from UBS Project MARBLE 

Shield: [![CC BY-SA 4.0][cc-by-sa-shield]][cc-by-sa]

This work is licensed under a
[Creative Commons Attribution-ShareAlike 4.0 International License][cc-by-sa].

[![CC BY-SA 4.0][cc-by-sa-image]][cc-by-sa]

[cc-by-sa]: http://creativecommons.org/licenses/by-sa/4.0/
[cc-by-sa-image]: https://licensebuttons.net/l/by-sa/4.0/88x31.png
[cc-by-sa-shield]: https://img.shields.io/badge/License-CC%20BY--SA%204.0-lightgrey.svg

(© United Bible Societies 2023)

This is a collection of almost 200 files in SVG and GeoJSON formats containing the geographic coordinates of routes linked to Bible stories. These routes can be overlaid on Biblical maps and provide details about journeys made by Biblical figures. These routes are part of a collection of data created for UBS by Dr. Leen Ritmeyer.

## Bible references for each route

`route-references.csv` lists every route with the Bible passages it belongs to. It is UTF-8, comma-separated, with one row per route and a header row. The columns are:

| Column | Content |
|---|---|
| `route` | The route's file name without extension, as in `GeoJsonRoutes` and `SVG-Routes` |
| `geojson`, `svg` | The route's files |
| `event` | The Bible event or events whose map shows the route, numbered as in `metadata.csv` |
| `map` | The name Dr. Ritmeyer gave the map that the route was drawn for |
| `references` | The Bible references in Dr. Ritmeyer's description of that map, in the order he gives them |
| `description` | His description of the map: the route, the places on it and the passages |
| `event_references` | The Bible references in the storyline of the event. Use these when `references` is empty |
| `passages` | The verses where the journey itself is told, for every route |

References are written with the three-letter USFM book codes and English (KJV) versification, one passage at a time and separated by semicolons, for example `2SA 8:2; 2SA 8:3; 2SA 8:5` or `2KI 18:13-19:8`. A reference to a whole chapter (`GEN 26`) is a chapter heading in the description. The references were taken from the descriptions as written. A description may also cite a passage that is only background to the route, such as a place's earlier history. `passages` leaves such background out, and is in the order of the Bible.

Some routes need a note:

- `004. Abram's Journey from the Negev to Egypt` and `005. Abram's Journey to Egypt` are the same line, so both rows give map 5 of the event *Abram in the Land*.
- `151. Gedaliah` is map 152 in the descriptions.
- `199b. Paul to Tarsus` is the last stage of map 199b, Paul's voyage from Caesarea to Tarsus (`ACT 9:30`).
- `170b. Storm` is the map *Storm* and `202. First Missionary Journey` the map *1st Missionary Journey*.
- `213. Seven Churches of Revelation.geojson` was rebuilt from its SVG, which was the only file of this route. The line was placed by fitting it to the seven cities and Patmos, and lies within 1–4 km of each.
- `023. Beersheba to Haran` is used in two events: Abraham's servant going to Haran (Gen 24) and Jacob going to Haran (Gen 28).

