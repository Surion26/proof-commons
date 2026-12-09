#!/usr/bin/env python3
"""Check every submitted solution and build the scoreboard.

For each file `solutions/TNN/<github-username>.lean` this script

1. checks the file name and a list of text rules (see FORBIDDEN below),
2. lets Lean check the proof against the fixed claim `TNN.Statement`,
3. reads which axioms the proof relies on and accepts only the standard ones.

It then writes the scoreboard. The script fails (exit code 1) if any
solution is rejected.

Usage (from the repository root, after `lake build`):

    python3 scripts/check.py --scoreboard-out SCOREBOARD.md

This is a prototype. The text rules block known tricks, but the checker has
not been audited. If you find a loophole, please open an issue.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOLUTIONS = ROOT / "solutions"
TMP = ROOT / ".check-tmp"

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
MAX_BYTES = 20_000
TIMEOUT_SECONDS = 300

TASK_DIR_RE = re.compile(r"^T\d\d$")
# GitHub user names: letters, digits and single hyphens, at most 39 characters.
NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")

# Text rules. Each entry is (pattern, what to tell the participant).
FORBIDDEN = [
    (r"\bsorry\b", "`sorry` is not a proof"),
    (r"\baxiom\b", "new axioms are not allowed"),
    (r"(?m)^\s*#", "commands starting with `#` are not allowed"),
    (r"/-", "block and doc comments are not allowed; use `--` line comments"),
    (r"[«»]", "the characters « and » are not allowed"),
    (
        r"\b(?:macro|macro_rules|syntax|elab|elab_rules|notation|infix|infixl|infixr"
        r"|prefix|postfix|declare_syntax_cat|run_cmd|run_elab|run_meta"
        r"|initialize|builtin_initialize|include_str)\b",
        "new syntax, macros and compile-time programs are not allowed",
    ),
    (
        r"\b(?:unsafe|extern|implemented_by|native_decide|csimp|opaque|partial)\b",
        "this keyword is not allowed in solutions",
    ),
    (r"\bset_option\b", "`set_option` is not allowed"),
    (r"\battribute\b|@\[", "attributes are not allowed"),
    (r"\b(?:local|scoped)\b", "`local` and `scoped` are not allowed"),
    (r"\b(?:Lean|IO|System)\b", "the names `Lean`, `IO` and `System` are not allowed"),
]

AXIOM_LINE_RE = re.compile(
    r"^(?:\S+:\d+:\d+: (?:info: )?)?'solution' "
    r"(?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])\s*$"
)


def load_tasks() -> dict[str, dict]:
    tasks = json.loads((ROOT / "tasks.json").read_text(encoding="utf-8"))
    return {t["id"]: t for t in tasks}


def code_lines(text: str) -> list[str]:
    """Lines that are neither empty nor `--` comments."""
    return [
        line
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("--")
    ]


def lint(task_id: str, name: str, raw: bytes) -> str | None:
    """Return a reason for rejection, or None if the text rules pass."""
    if not NAME_RE.match(name):
        return "the file name must be a GitHub user name followed by `.lean`"
    if len(raw) > MAX_BYTES:
        return f"the file is larger than {MAX_BYTES} bytes"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return "the file is not valid UTF-8 text"

    lines = code_lines(text)
    expected_import = f"import ProofCommons.Tasks.{task_id}"
    if not lines or lines[0].strip() != expected_import:
        return f"the first line must be exactly `{expected_import}`"
    if len(re.findall(r"\bimport\b", text)) != 1:
        return "only the one import of the task file is allowed"

    for pattern, reason in FORBIDDEN:
        if re.search(pattern, text):
            return reason

    header = rf"(?m)^theorem solution\s*:\s*{task_id}\.Statement\s*:="
    if len(re.findall(header, text)) != 1:
        return (
            f"the file must contain exactly one line starting with "
            f"`theorem solution : {task_id}.Statement :=`"
        )
    return None


def run_lean(task_id: str, name: str, text: str) -> tuple[bool, str]:
    """Let Lean check the proof. Returns (accepted, message)."""
    TMP.mkdir(exist_ok=True)
    check_file = TMP / f"{task_id}_{name}.lean"
    check_file.write_text(
        text
        + "\n\n#print axioms solution\n"
        + f"example : {task_id}.Statement := solution\n",
        encoding="utf-8",
    )
    try:
        proc = subprocess.run(
            ["lake", "env", "lean", str(check_file)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return False, f"Lean did not finish within {TIMEOUT_SECONDS} seconds"
    finally:
        check_file.unlink(missing_ok=True)

    output = (proc.stdout + "\n" + proc.stderr).strip()
    if proc.returncode != 0:
        tail = "\n".join(output.splitlines()[-15:])
        return False, "Lean reported an error:\n" + tail

    matches = [m for line in proc.stdout.splitlines() if (m := AXIOM_LINE_RE.match(line))]
    if len(matches) != 1:
        return False, "could not read Lean's axiom report for `solution`"
    listed = matches[0].group(1)
    axioms = {a.strip() for a in listed.split(",")} if listed else set()
    extra = sorted(axioms - ALLOWED_AXIOMS)
    if extra:
        return False, "the proof relies on axioms that are not allowed: " + ", ".join(extra)
    return True, "accepted"


def added_on(path: Path) -> str | None:
    """UTC time at which the file was first added to the history, if known."""
    try:
        proc = subprocess.run(
            [
                "git", "log", "--diff-filter=A", "--format=%cd",
                "--date=format-local:%Y-%m-%d %H:%M", "--", str(path.relative_to(ROOT)),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={**os.environ, "TZ": "UTC"},
        )
    except OSError:
        return None
    stamps = [s for s in proc.stdout.splitlines() if s.strip()]
    return stamps[-1] if stamps else None


def collect(tasks: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """Check everything under `solutions/`. Returns (results, stray paths)."""
    results: list[dict] = []
    stray: list[str] = []
    if not SOLUTIONS.is_dir():
        return results, stray
    for task_dir in sorted(SOLUTIONS.iterdir()):
        rel_dir = task_dir.relative_to(ROOT).as_posix()
        if not task_dir.is_dir() or not TASK_DIR_RE.match(task_dir.name) or task_dir.name not in tasks:
            stray.append(rel_dir)
            continue
        for file in sorted(task_dir.iterdir()):
            rel = file.relative_to(ROOT).as_posix()
            if not file.is_file() or file.is_symlink() or file.suffix != ".lean":
                stray.append(rel)
                continue
            raw = file.read_bytes()
            reason = lint(task_dir.name, file.stem, raw)
            if reason is None:
                ok, message = run_lean(task_dir.name, file.stem, raw.decode("utf-8"))
            else:
                ok, message = False, reason
            results.append(
                {
                    "task": task_dir.name,
                    "name": file.stem,
                    "path": rel,
                    "ok": ok,
                    "message": message,
                    "added": added_on(file),
                }
            )
    return results, stray


def render_scoreboard(tasks: dict[str, dict], results: list[dict]) -> str:
    valid: dict[str, list[dict]] = {tid: [] for tid in tasks}
    for r in results:
        if r["ok"]:
            valid[r["task"]].append(r)
    for entries in valid.values():
        # Earliest accepted proof first; files not yet in the history go last.
        entries.sort(key=lambda r: (r["added"] is None, r["added"] or "", r["name"].lower()))

    points: dict[str, int] = {}
    firsts: dict[str, list[str]] = {}
    for tid, entries in valid.items():
        if entries and tasks[tid]["points"] > 0:
            winner = entries[0]["name"]
            points[winner] = points.get(winner, 0) + tasks[tid]["points"]
            firsts.setdefault(winner, []).append(tid)

    out = [
        "# Scoreboard",
        "",
        "_Generated automatically by `scripts/check.py`. Do not edit by hand._",
        "",
        "Points are a plain counter. They have no monetary value and will never be",
        "converted into anything.",
        "",
        "## Ranking",
        "",
    ]
    if points:
        out += ["| Rank | Participant | Points | Tasks solved first |", "| --- | --- | --- | --- |"]
        ranking = sorted(points.items(), key=lambda kv: (-kv[1], kv[0].lower()))
        for rank, (name, pts) in enumerate(ranking, start=1):
            out.append(f"| {rank} | {name} | {pts} | {', '.join(sorted(firsts[name]))} |")
    else:
        out.append("No points have been awarded yet.")

    out += [
        "",
        "## Tasks",
        "",
        "| Task | Title | Level | Points | First valid proof | Accepted (UTC) | Also solved by |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for tid, task in tasks.items():
        entries = valid[tid]
        first = entries[0]["name"] if entries else "open"
        when = (entries[0]["added"] or "pending") if entries else ""
        others = ", ".join(e["name"] for e in entries[1:])
        out.append(
            f"| {tid} | {task['title']} | {task['level']} | {task['points']} "
            f"| {first} | {when} | {others} |"
        )
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scoreboard-out", type=Path, help="where to write the scoreboard")
    args = parser.parse_args()

    tasks = load_tasks()
    results, stray = collect(tasks)

    report = []
    for r in results:
        mark = "OK  " if r["ok"] else "FAIL"
        report.append(f"{mark} {r['path']}: {r['message']}")
    for path in stray:
        report.append(f"FAIL {path}: only files named solutions/TNN/<github-username>.lean belong here")
    if not report:
        report.append("No solutions found.")
    print("\n".join(report))

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write("### Proof check\n\n```\n" + "\n".join(report) + "\n```\n")

    if args.scoreboard_out:
        args.scoreboard_out.parent.mkdir(parents=True, exist_ok=True)
        args.scoreboard_out.write_text(render_scoreboard(tasks, results), encoding="utf-8")

    failed = stray or any(not r["ok"] for r in results)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
