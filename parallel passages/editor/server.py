"""Parallel Passages Editor. Local web app, standard library only.

    python server.py            then open http://localhost:8798

Edits ../ParallelPassages-MACULA.xml; every change is saved at once. See README.md.
"""
import json
import os
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import store
from texts import RefError, Texts, load_config, parse_ref

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("PP_DATA_DIR", HERE.parent))        # PP_DATA_DIR: for tests, on a copy
MASTER = DATA / "ParallelPassages-MACULA.xml"
ORIGINAL = DATA / "ParallelPassages.xml"                       # never written
EXPORT = DATA / "ParallelPassages-old-format.xml"
BACKUPS = DATA / "backups" if "PP_DATA_DIR" in os.environ else HERE / "backups"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


class EditError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Editor:
    def __init__(self, texts):
        self.texts = texts
        self.lock = threading.RLock()
        self.undo_stack = []
        self.backed_up = False
        self.load()

    def load(self):
        self.passages = store.read_new(MASTER)
        self.stamp = MASTER.stat().st_mtime_ns

    def reload(self):
        self.load()
        self.undo_stack.clear()

    def position(self, id_):
        for i, p in enumerate(self.passages):
            if p["id"] == id_:
                return i
        raise EditError(f"Passage {id_} does not exist any more.", 404)

    def commit(self, passages, label):
        """Save a new list of passages; memory only changes when the file has been written."""
        if MASTER.stat().st_mtime_ns != self.stamp:
            raise EditError("The file was changed outside the editor. Click “Reload file” first.", 409)
        if not self.backed_up:
            BACKUPS.mkdir(exist_ok=True)
            shutil.copy2(MASTER, BACKUPS / f"ParallelPassages-MACULA-{time.strftime('%Y%m%d-%H%M%S')}.xml")
            self.backed_up = True
        store.write_new(passages, MASTER)
        self.stamp = MASTER.stat().st_mtime_ns
        self.undo_stack = self.undo_stack[-199:] + [(label, self.passages)]
        self.passages = passages

    def undo(self):
        if not self.undo_stack:
            raise EditError("Nothing to undo.")
        label, before = self.undo_stack[-1]
        stack = self.undo_stack[:-1]
        self.commit(before, label)
        self.undo_stack = stack
        return label

    # ---- views ----
    def summary(self, p):
        kinds = {store.is_nt(r["ref"]) for r in p["rows"]}
        return {"id": p["id"], "refs": [r["ref"] for r in p["rows"]],
                "kind": "quote" if len(kinds) == 2 else "nt" if kinds == {True} else "ot",
                "check": sorted({c for r in p["rows"] for c in r["check"]})}

    def view(self, p):
        rows = []
        for r in p["rows"]:
            row = dict(r)
            try:
                row["units"] = self.texts.units(r["text"], r["ref"])
            except RefError as e:
                row["units"], row["error"] = [], str(e)
            rows.append(row)
        return dict(self.summary(p), rows=rows, undo=len(self.undo_stack))

    # ---- edits ----
    def clean_rows(self, rows):
        nt = {store.is_nt(str(r.get("ref"))) for r in rows}
        out = []
        for r in rows:
            ref, text = r["ref"], r["text"]
            parse_ref(ref)
            wanted = "UBSGNT5" if store.is_nt(ref) else "LXX" if len(nt) == 2 else "MACULA"
            if text != wanted:
                raise EditError("A passage with New Testament verses compares the Greek (Septuagint), one without "
                                "them the Hebrew. Make a new passage for the other comparison.")
            known = {t["id"] for u in self.texts.units(text, ref) for t in u if t["id"]}
            row = {"ref": ref, "text": text, "check": sorted(set(r.get("check", [])) & set(store.CHECKS))}
            for field in ("scores", "breaks"):
                row[field] = {}
                for i, x in r.get(field, {}).items():
                    if i not in known or type(x) is not int or x not in (0, 1, 2):
                        raise EditError(f"{ref}: invalid score or word id {i}.")
                    if x:
                        row[field][i] = x
            out.append(row)
        return out

    def save(self, id_, rows, base):
        i = self.position(id_)
        old = self.passages[i]
        if base != [r["ref"] for r in old["rows"]]:
            raise EditError("This passage was changed in another window. Open it again.", 409)
        new = {"id": id_, "rows": self.clean_rows(rows)}
        self.commit(self.passages[:i] + [new] + self.passages[i + 1:], f"edit of passage {id_}")
        return self.view(new)

    def blank_row(self, ref, with_greek):
        ref = " ".join(ref.upper().split())
        text = "UBSGNT5" if store.is_nt(ref) else "LXX" if with_greek else "MACULA"
        units = self.texts.units(text, ref)
        return {"ref": ref, "text": text, "scores": {}, "breaks": {}, "check": [], "units": units}

    def new_passage(self, refs, after):
        refs = [" ".join(r.upper().split()) for r in refs if r.strip()]
        if len(refs) < 2:
            raise EditError("Give at least two references, separated by a semicolon.")
        mixed = len({store.is_nt(r) for r in refs}) == 2
        rows = [{k: v for k, v in self.blank_row(r, mixed).items() if k != "units"} for r in refs]
        # never reuse the number of a deleted original passage: it links to the original file
        id_ = max([p["id"] for p in self.passages] + [len(self.original())] +
                  [p["id"] for _, ps in self.undo_stack for p in ps]) + 1
        i = self.position(after) + 1 if after else len(self.passages)
        self.commit(self.passages[:i] + [{"id": id_, "rows": rows}] + self.passages[i:], f"new passage {id_}")
        return id_

    def delete(self, id_):
        i = self.position(id_)
        self.commit(self.passages[:i] + self.passages[i + 1:], f"deletion of passage {id_}")

    def move(self, id_, step):
        i = self.position(id_)
        j = i + (1 if step > 0 else -1)
        if not 0 <= j < len(self.passages):
            raise EditError("The passage is already at the end of the list.")
        ps = list(self.passages)
        ps[i], ps[j] = ps[j], ps[i]
        self.commit(ps, f"move of passage {id_}")

    def original(self):
        return store.read_old(ORIGINAL)

    def export(self):
        skipped = store.write_old(self.texts, self.passages, self.original(), EXPORT)
        return {"file": str(EXPORT), "passages": len(self.passages) - len(skipped), "skipped": skipped}


class Handler(BaseHTTPRequestHandler):
    editor = None

    def log_message(self, *a):
        pass

    def reply(self, body, status=200, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def handle_safely(self, work):
        # only this computer's own pages: no other site may reach the editor through the browser
        if self.headers.get("Host", "").split(":")[0] not in ("localhost", "127.0.0.1"):
            return self.reply({"error": "Forbidden"}, 403)
        try:
            with self.editor.lock:
                work()
        except EditError as e:
            self.reply({"error": str(e)}, e.status)
        except RefError as e:
            self.reply({"error": str(e)}, 400)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            self.reply({"error": f"Invalid request: {e}"}, 400)
        except OSError as e:
            self.reply({"error": f"The file could not be read or written: {e}"}, 500)

    def do_GET(self):
        self.handle_safely(self.get)

    def do_POST(self):
        self.handle_safely(self.post)

    def get(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        ed = self.editor
        if url.path in STATIC:
            name, kind = STATIC[url.path]
            self.reply((HERE / "static" / name).read_bytes(), kind=kind)
        elif url.path == "/api/list":
            self.reply({"passages": [ed.summary(p) for p in ed.passages], "checks": store.CHECKS,
                        "undo": len(ed.undo_stack)})
        elif url.path == "/api/passage":
            self.reply(ed.view(ed.passages[ed.position(int(q["id"]))]))
        elif url.path == "/api/verse":
            self.reply(ed.blank_row(q["ref"], q.get("greek") == "1"))
        else:
            self.reply({"error": "Not found"}, 404)

    def post(self):
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.reply({"error": "Send JSON."}, 415)
        b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        ed, path = self.editor, self.path
        if path == "/api/save":
            self.reply(ed.save(b["id"], b["rows"], b["base"]))
        elif path == "/api/new":
            self.reply({"id": ed.new_passage(b["refs"], b.get("after"))})
        elif path == "/api/delete":
            ed.delete(b["id"])
            self.reply({})
        elif path == "/api/move":
            ed.move(b["id"], b["step"])
            self.reply({})
        elif path == "/api/undo":
            self.reply({"undone": ed.undo()})
        elif path == "/api/reload":
            ed.reload()
            self.reply({})
        elif path == "/api/export":
            self.reply(ed.export())
        else:
            self.reply({"error": "Not found"}, 404)


def main():
    if not MASTER.exists():
        raise SystemExit("ParallelPassages-MACULA.xml is missing; run convert.py first.")
    config = load_config()
    port = int(os.environ.get("PP_PORT", config.get("port", 8798)))
    print("Reading the texts...", flush=True)
    Handler.editor = Editor(Texts(config))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Parallel Passages Editor running at http://localhost:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
