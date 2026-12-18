"""DOC-001a: the acceptance matrix repeats TODO.md and nothing else."""
import importlib.util
import os

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
_spec = importlib.util.spec_from_file_location("acceptance_matrix", os.path.join(ROOT, "tools", "v32", "acceptance_matrix.py"))
AM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AM)


def test_every_entry_appears_once_with_its_status():
    text = open(os.path.join(ROOT, "TODO.md"), encoding="utf-8").read()
    doc = AM.TC.parse(text)
    md = AM.build(text, "test")
    rows = [line for line in md.splitlines() if line.startswith("| [")]
    assert len(rows) == len(doc["order"])
    for tid, row in zip([t for p in AM.TC.PRIORITIES for t in doc["order"]
                         if doc["tasks"][t]["fields"].get("Priorität") == p], rows):
        st = doc["tasks"][tid]["fields"]["Status"]
        assert row.startswith(f"| [{tid}](") and f"| {st} |" in row.replace("**", "")


def test_links_are_rewritten_relative_to_docs_v32():
    assert AM.relink("[a](src/x.py) [b](https://e.org) [c](#y)") == "[a](../../src/x.py) [b](https://e.org) [c](#y)"
