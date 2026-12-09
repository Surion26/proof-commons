#!/usr/bin/env python3
"""Let Lean check the proof attempts and count how each task stands.

Usage:  python3 classify.py LEAN_DIR [EXPECTED_JSON]

A task counts as settled only if Lean accepts the theorem and its axiom
report lists nothing beyond the three standard axioms. With EXPECTED_JSON
the exit code is 1 if the outcome differs from the recorded one.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
SETTLED_RE = re.compile(r"^theorem Settled\.(\w+)\s*:\s*(¬\s*)?NeverFails\.(\w+)", re.M)


def lean(lean_dir: Path, name: str, text: str, timeout: int = 2400) -> str:
    path = lean_dir / name
    path.write_text(text, encoding="utf-8")
    try:
        proc = subprocess.run(
            ["lake", "env", "lean", name], cwd=lean_dir, capture_output=True, text=True, timeout=timeout
        )
        out = proc.stdout + "\n" + proc.stderr
    except subprocess.TimeoutExpired:
        out = f"timed out after {timeout} seconds"
    finally:
        path.unlink(missing_ok=True)
    return out


def axioms(output: str, name: str) -> set[str] | None:
    found = re.findall(
        r"'" + re.escape(name) + r"' (does not depend on any axioms|depends on axioms: \[([^\]]*)\])", output
    )
    if len(found) != 1:
        return None
    return {a.strip() for a in found[0][1].split(",") if a.strip()}


def clean(ax: set[str] | None) -> bool:
    return ax is not None and ax <= ALLOWED


def show(title: str, text: str, limit: int = 400) -> None:
    print(f"::group::{title}")
    lines = text.strip().splitlines()
    print("\n".join(lines[:limit]))
    if len(lines) > limit:
        print(f"... ({len(lines) - limit} more lines)")
    print("::endgroup::", flush=True)


def main() -> int:
    lean_dir = Path(sys.argv[1])
    tasks = json.loads((lean_dir / "tasks.json").read_text(encoding="utf-8"))
    ns = tasks[0]["lean_name"].split(".")[0]

    auto_src = (lean_dir / "Auto.lean").read_text(encoding="utf-8")
    auto_out = lean(lean_dir, "AutoCheck.lean", auto_src + "\n" + "\n".join(
        f"#print axioms {ns}.Auto.{t['id']}" for t in tasks) + "\n")
    show("Lean's output for the automatic attempts", auto_out)

    settled_out, by_hand = "", {}
    settled_path = lean_dir / "Settled.lean"
    if settled_path.is_file():
        settled_src = settled_path.read_text(encoding="utf-8")
        for m in SETTLED_RE.finditer(settled_src):
            if m.group(1) == m.group(3):
                by_hand[m.group(1)] = "refuted" if m.group(2) else "proved"
        settled_out = lean(lean_dir, "SettledCheck.lean", settled_src + "\n" + "\n".join(
            f"#print axioms {ns}.Settled.{tid}" for tid in by_hand) + "\n")
        show("Lean's output for the hand-written proofs", settled_out)

    # Does the Lean model return the checksums the Rust tests expect?
    sanity = "not checked"
    sanity_path = lean_dir / "Sanity.lean"
    if sanity_path.is_file():
        sanity_src = sanity_path.read_text(encoding="utf-8")
        sanity_out = lean(lean_dir, "SanityCheck.lean", sanity_src)
        show("Lean's output for the comparison with the Rust tests", sanity_out or "(no messages)")
        n = len(re.findall(r"^#guard", sanity_src, re.M))
        sanity = f"{n} of {n} match" if "error" not in sanity_out else "MISMATCH or error"

    rows, counts = [], {"proved automatically": 0, "proved by hand": 0, "refuted by hand": 0, "open": 0}
    for t in tasks:
        if clean(axioms(auto_out, f"{ns}.Auto.{t['id']}")):
            state = "proved automatically"
        elif t["id"] in by_hand and clean(axioms(settled_out, f"{ns}.Settled.{t['id']}")):
            state = f"{by_hand[t['id']]} by hand"
        else:
            state = "open"
        counts[state] += 1
        rows.append((t["rust_path"], state))

    report = ["| Rust function | \"never fails\" |", "|---|---|"]
    report += [f"| `{path}` | {state} |" for path, state in rows]
    report += ["", f"{len(tasks)} tasks: " + ", ".join(f"{n} {k}" for k, n in counts.items())]
    report += ["", f"Checksums of the Lean model against the Rust library's own tests: {sanity}"]
    text = "\n".join(report)
    print(text, flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("### Tasks generated from the Rust library\n\n" + text + "\n")
    result = {"counts": counts, "sanity": sanity, "tasks": [{"rust_path": p, "state": s} for p, s in rows]}
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    (lean_dir / "result.json").write_text(text, encoding="utf-8")
    if len(sys.argv) > 2:
        expected = Path(sys.argv[2])
        if not expected.is_file() or expected.read_text(encoding="utf-8") != text:
            print("The outcome differs from the recorded one (software/expected.json):")
            print(text)
            return 1
        print("The outcome is the recorded one (software/expected.json).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
