"""Positive and negative tests for tools/todo/todo_check.py (TODO-001)."""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "todo" / "todo_check.py"
HOOK = ROOT / "tools" / "todo" / "pre-commit"
spec = importlib.util.spec_from_file_location("todo_check", TOOL)
tc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tc)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def entry(tid, status="OFFEN", prio="P1", deps="keine", beleg="ausstehend", stand="Noch nicht gemessen",
          extra=(), date="2026-12-17", title="Titel"):
    lines = [f"### {tid} – {title}", f"- Status: {status}", f"- Priorität: {prio}", "- Bereich: Test",
             f"- Abhängigkeiten: {deps}", "- Abnahme: Kriterium", f"- Stand: {stand}", f"- Beleg: {beleg}",
             "- Restarbeit: alles", "- Verantwortlich: Entwicklung", f"- Aktualisiert: {date}"]
    lines += [f"- {k}: {v}" for k, v in extra]
    return "\n".join(lines) + "\n"


def doc(*entries, log=("| 2026-12-17 | A-001 | OFFEN | angelegt | alles |",), regen=True):
    text = ("# TODO\n\n" + tc.GEN_BEGIN + "\n" + tc.GEN_END + "\n\n## Aufgaben\n\n" + "\n".join(entries)
            + "\n" + tc.LOG_HEADER + "\n\n| Datum | ID | Status | Ergebnis | Offener Rest |\n|---|---|---|---|---|\n"
            + "\n".join(log) + "\n")
    return tc.regenerate(text) if regen else text


def errors(text, root=None):
    return tc.check_text(text, root)


# ---------------------------------------------------------------- content
def test_valid_document_passes():
    assert errors(doc(entry("A-001"), entry("A-001a", deps="A-002"), entry("A-002"))) == []


@pytest.mark.parametrize("bad,needle", [
    (entry("A-001", status="FERTIG"), "unbekannter Status"),
    (entry("A-001", prio="P9"), "unbekannte Priorität"),
    (entry("A-001", deps="Z-999"), "unbekannte Abhängigkeit"),
    (entry("A-001", date="17.12.2026"), "kein Datum"),
    (entry("A-001").replace("- Abnahme: Kriterium\n", ""), "Pflichtfeld 'Abnahme'"),
    (entry("A-001", status="BLOCKIERT"), "Fehlende Voraussetzung"),
    (entry("A-001", status="EXTERN"), "Erwarteter Beleg"),
    (entry("A-001", status="VERWORFEN"), "Begründung"),
    (entry("A-001", status="ERLEDIGT", extra=[("Abnahmenachweis", "x")]), "ohne relativen Beleglink"),
    (entry("A-001", status="ERLEDIGT"), "Abnahmenachweis"),
])
def test_invalid_entries_fail(bad, needle):
    errs = errors(doc(bad))
    assert any(needle in e for e in errs), errs


def test_duplicate_id_and_missing_parent_and_cycle():
    assert any("doppelte ID" in e for e in errors(doc(entry("A-001"), entry("A-001"))))
    assert any("Oberaufgabe" in e for e in errors(doc(entry("A-001"), entry("B-001a"))))
    errs = errors(doc(entry("A-001", deps="A-002"), entry("A-002", deps="A-001")))
    assert any("zyklus" in e for e in errs)


def test_evidence_path_must_exist(tmp_path):
    (tmp_path / "rep.md").write_text("x")
    ok = entry("A-001", status="ERLEDIGT", beleg="[Bericht](rep.md)", extra=[("Abnahmenachweis", "geprüft")])
    assert errors(doc(ok), tmp_path) == []
    bad = entry("A-001", status="ERLEDIGT", beleg="[Bericht](fehlt.md)", extra=[("Abnahmenachweis", "geprüft")])
    assert any("existiert nicht" in e for e in errors(doc(bad), tmp_path))


def test_done_parent_with_open_subtask_fails(tmp_path):
    (tmp_path / "rep.md").write_text("x")
    parent = entry("A-001", status="ERLEDIGT", beleg="[r](rep.md)", extra=[("Abnahmenachweis", "ok")])
    assert any("Unterpunkt A-001a" in e for e in errors(doc(parent, entry("A-001a")), tmp_path))


def test_stale_summary_and_log_checks():
    stale = doc(entry("A-001"), regen=False).replace(tc.GEN_BEGIN + "\n" + tc.GEN_END, tc.GEN_BEGIN + "\nalt\n" + tc.GEN_END)
    assert any("veraltet" in e for e in errors(stale))
    assert any("unbekannte ID" in e for e in errors(doc(entry("A-001"), log=("| 2026-12-17 | X-001 | OFFEN | a | b |",))))
    assert any("Änderungsprotokoll ohne" in e for e in errors(doc(entry("A-001"), log=())))


def test_generate_is_idempotent_and_keeps_entries():
    text = doc(entry("A-001"), entry("A-002", status="EXTERN", extra=[("Rolle", "r"), ("Verfahren", "v"), ("Erwarteter Beleg", "b")]))
    assert tc.regenerate(text) == text
    body = text.split(tc.GEN_END, 1)[1]
    assert tc.regenerate(text.replace("| **Summe** |", "| **Summe!** |")).split(tc.GEN_END, 1)[1] == body
    assert "Offene externe Abnahmen (1)" in text


def test_repository_todo_is_valid():
    """The real TODO.md passes the content check (same as make todo-check)."""
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(ROOT), "check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


# ---------------------------------------------------------------- git change check
def sh(cwd, *args, check=True):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    env.pop("GITHUB_ACTIONS", None)
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=check, env=env)


def run_tool(cwd, *args, env=None):
    e = dict(os.environ)
    e.pop("GITHUB_ACTIONS", None)
    e.pop("GITHUB_EVENT_NAME", None)
    e.update(env or {})
    return subprocess.run([sys.executable, str(TOOL), "--root", str(cwd), *args], capture_output=True, text=True, env=e)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    sh(r, "git", "init", "-q", "-b", "dev")
    (r / "code.py").write_text("x = 1\n")
    (r / "TODO.md").write_text(doc(entry("A-001"), entry("A-002")))
    sh(r, "git", "add", "-A")
    sh(r, "git", "commit", "-qm", "base")
    return r


def commit(r, msg="c"):
    sh(r, "git", "add", "-A")
    sh(r, "git", "commit", "-qm", msg)


def write_todo(r, *entries, log_extra=()):
    log = ("| 2026-12-17 | A-001 | OFFEN | angelegt | alles |",) + tuple(log_extra)
    (r / "TODO.md").write_text(doc(*entries, log=log))


def test_code_change_without_todo_fails(repo):
    (repo / "code.py").write_text("x = 2\n")
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 1 and "aber TODO.md nicht" in r.stdout


def test_documented_change_passes(repo):
    (repo / "code.py").write_text("x = 2\n")
    write_todo(repo, entry("A-001", status="IN_ARBEIT", stand="x auf 2 gesetzt"), entry("A-002"),
               log_extra=("| 2026-12-17 | A-001 | OFFEN → IN_ARBEIT | x auf 2 gesetzt | Tests |",))
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 0, r.stdout


def test_date_or_whitespace_or_counts_only_fail(repo):
    (repo / "code.py").write_text("x = 2\n")
    write_todo(repo, entry("A-001", date="2026-12-16"), entry("A-002"),
               log_extra=("| 2026-12-17 | A-001 | OFFEN | Datum | - |",))
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 1 and "substanziell" in r.stdout
    # whitespace only inside a field
    (repo / "code.py").write_text("x = 3\n")
    (repo / "TODO.md").write_text((repo / "TODO.md").read_text().replace("- Abnahme: Kriterium", "- Abnahme:   Kriterium  ", 1))
    commit(repo)
    assert run_tool(repo, "diff", "--base", "HEAD~1").returncode == 1


def test_entry_update_without_log_row_fails(repo):
    (repo / "code.py").write_text("x = 2\n")
    write_todo(repo, entry("A-001", stand="x = 2"), entry("A-002"))
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 1 and "Änderungsprotokoll" in r.stdout


def test_lost_id_fails_even_for_pure_task_maintenance(repo):
    write_todo(repo, entry("A-001"), log_extra=("| 2026-12-17 | A-001 | OFFEN | A-002 gelöscht | - |",))
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 1 and "A-002 wurde entfernt" in r.stdout


def test_unproven_done_fails_and_regression_can_reopen(repo):
    (repo / "code.py").write_text("x = 2\n")
    write_todo(repo, entry("A-001", status="ERLEDIGT", extra=[("Abnahmenachweis", "behauptet")]), entry("A-002"),
               log_extra=("| 2026-12-17 | A-001 | ERLEDIGT | behauptet | - |",))
    commit(repo)
    assert run_tool(repo, "diff", "--base", "HEAD~1").returncode == 1
    # proven completion
    (repo / "test_x.py").write_text("def test(): pass\n")
    write_todo(repo, entry("A-001", status="ERLEDIGT", beleg="[Test](test_x.py)", extra=[("Abnahmenachweis", "Test grün")]),
               entry("A-002"), log_extra=("| 2026-12-17 | A-001 | ERLEDIGT | Test grün | - |",))
    commit(repo)
    assert run_tool(repo, "diff", "--base", "HEAD~1").returncode == 0
    # regression: reopen the original id
    (repo / "code.py").write_text("x = 9\n")
    write_todo(repo, entry("A-001", status="OFFEN", beleg="[Test](test_x.py)", stand="Regression: x = 9 bricht Test"),
               entry("A-002"), log_extra=("| 2026-12-17 | A-001 | ERLEDIGT → OFFEN | Regression gefunden | Fix |",))
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 0, r.stdout


def test_pure_task_maintenance_and_generated_manifest_pass(repo):
    write_todo(repo, entry("A-001"), entry("A-002"), entry("A-003"),
               log_extra=("| 2026-12-17 | A-003 | neu: OFFEN | entdeckt | alles |",))
    commit(repo)
    assert run_tool(repo, "diff", "--base", "HEAD~1").returncode == 0
    (repo / "SHA256SUMS").write_text("abc  code.py\n")
    commit(repo)
    assert run_tool(repo, "diff", "--base", "HEAD~1").returncode == 0


def test_rename_without_todo_fails(repo):
    sh(repo, "git", "mv", "code.py", "moved.py")
    commit(repo)
    r = run_tool(repo, "diff", "--base", "HEAD~1")
    assert r.returncode == 1 and "moved.py" in r.stdout


def test_initial_introduction(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    sh(r, "git", "init", "-q", "-b", "dev")
    (r / "code.py").write_text("x = 1\n")
    commit(r, "old history without TODO")
    (r / "TODO.md").write_text(doc(entry("A-001")))
    (r / "code.py").write_text("x = 2\n")
    commit(r)
    out = run_tool(r, "diff", "--base", "HEAD~1")
    assert out.returncode == 0 and "Einführung" in out.stdout


def test_missing_base_reports_skipped_comparison(repo):
    out = run_tool(repo, "diff", "--base", "0" * 40)
    assert out.returncode == 0 and "NICHT AUSGEFÜHRT" in out.stdout
    out = run_tool(repo, "ci", env={"GITHUB_EVENT_NAME": "push", "TODO_BEFORE_SHA": "0" * 40})
    assert out.returncode == 0 and "NICHT AUSGEFÜHRT" in out.stdout


def test_shallow_clone_and_new_branch(repo, tmp_path):
    (repo / "code.py").write_text("x = 2\n")
    commit(repo, "undocumented")
    shallow = tmp_path / "shallow"
    sh(tmp_path, "git", "clone", "-q", "--depth", "1", f"file://{repo}", str(shallow))
    before = sh(repo, "git", "rev-parse", "HEAD~1").stdout.strip()
    out = run_tool(shallow, "ci", env={"GITHUB_EVENT_NAME": "push", "TODO_BEFORE_SHA": before})
    assert out.returncode == 0 and "NICHT AUSGEFÜHRT" in out.stdout   # base absent: visible skip, no fake pass
    full = tmp_path / "full"
    sh(tmp_path, "git", "clone", "-q", f"file://{repo}", str(full))
    out = run_tool(full, "ci", env={"GITHUB_EVENT_NAME": "push", "TODO_BEFORE_SHA": before})
    assert out.returncode == 1
    # new branch push (before = zeros) uses the merge base with origin/dev
    sh(full, "git", "checkout", "-q", "-b", "feature", "HEAD~1")
    (full / "code.py").write_text("x = 5\n")
    commit(full, "feature undocumented")
    out = run_tool(full, "ci", env={"GITHUB_EVENT_NAME": "push", "TODO_BEFORE_SHA": "0" * 40})
    assert out.returncode == 1 and "aber TODO.md nicht" in out.stdout
    # pull request: merge base with the target branch
    out = run_tool(full, "ci", env={"GITHUB_EVENT_NAME": "pull_request",
                                    "TODO_BASE_SHA": sh(full, "git", "rev-parse", "origin/dev").stdout.strip()})
    assert out.returncode == 1


def test_staged_mode_ignores_unstaged_todo(repo):
    (repo / "code.py").write_text("x = 2\n")
    sh(repo, "git", "add", "code.py")
    write_todo(repo, entry("A-001", stand="geändert"), entry("A-002"),
               log_extra=("| 2026-12-17 | A-001 | OFFEN | x = 2 | - |",))   # not staged
    out = run_tool(repo, "diff", "--base", "HEAD", "--staged")
    assert out.returncode == 1
    sh(repo, "git", "add", "TODO.md")
    out = run_tool(repo, "diff", "--base", "HEAD", "--staged")
    assert out.returncode == 0, out.stdout


def test_pre_commit_hook_blocks_undocumented_commit(repo):
    shutil.copytree(TOOL.parent, repo / "tools" / "todo")
    write_todo(repo, entry("A-001"), entry("A-002"), entry("TODO-001", stand="Hook eingebunden"),
               log_extra=("| 2026-12-17 | TODO-001 | neu | Hook eingebunden | - |",))
    commit(repo, "tools")
    (repo / "code.py").write_text("x = 2\n")
    sh(repo, "git", "add", "code.py")
    env = {"PYTHON": sys.executable}
    r = subprocess.run(["sh", str(repo / "tools/todo/pre-commit")], cwd=repo, capture_output=True, text=True,
                       env=dict(os.environ, **env))
    assert r.returncode == 1, r.stdout + r.stderr
    write_todo(repo, entry("A-001", stand="x = 2"), entry("A-002"), entry("TODO-001", stand="Hook eingebunden"),
               log_extra=("| 2026-12-17 | TODO-001 | neu | Hook eingebunden | - |",
                          "| 2026-12-17 | A-001 | OFFEN | x = 2 | - |"))
    sh(repo, "git", "add", "TODO.md")
    r = subprocess.run(["sh", str(repo / "tools/todo/pre-commit")], cwd=repo, capture_output=True, text=True,
                       env=dict(os.environ, **env))
    assert r.returncode == 0, r.stdout + r.stderr
