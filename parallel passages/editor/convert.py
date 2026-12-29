"""One-time conversion: ParallelPassages.xml -> ParallelPassages-MACULA.xml.
Refuses to overwrite an existing file (it holds the editing work); give another name to compare."""
import collections
import sys
from pathlib import Path

import store
from texts import Texts

DATA = Path(__file__).resolve().parent.parent


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "ParallelPassages-MACULA.xml"
    if target.exists():
        raise SystemExit(f"{target} already exists; not overwritten.")
    passages = store.convert(Texts(), store.read_old(DATA / "ParallelPassages.xml"))
    store.write_new(passages, target)
    rows = [r for p in passages for r in p["rows"]]
    print(len(passages), "passages,", len(rows), "verse rows written to", target)
    print(dict(collections.Counter((r["text"], c) for r in rows for c in r["check"] or ["ok"])))


if __name__ == "__main__":
    main()
