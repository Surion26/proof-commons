#!/usr/bin/env python3
"""Check a proof inside the project its task comes from (experimental).

A task is an open proof (`sorry`) at a recorded position in a public Lean
project. A submission is the text that replaces that `sorry`. This script

1. fetches the project at the recorded commit,
2. lets Lean check the file once as it is and notes which declarations use
   `sorry` and which axioms the task's declaration relies on,
3. puts the submitted text in place of the `sorry` and lets Lean check the
   file again,
4. accepts if there is no error, the declaration no longer uses `sorry`,
   it relies on no additional axioms, and every other open proof in the file
   is still there, unchanged.

It also reports whether the task is still open in the project today.

Usage (from the repository root, with `lake` on the PATH):

    python3 scripts/verify_in_project.py real/selftest.json

Limits of this prototype
- It handles declarations with a single open proof.
- Options are read from a `lakefile.toml`; a project that sets its options in
  a `lakefile.lean` is checked with Lean's default options.
- "Still open today" is a text comparison, not a proof.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import ALLOWED_AXIOMS, FORBIDDEN, MAX_BYTES  # noqa: E402  (same text rules as for solutions)

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
REMOTE_RE = re.compile(r"^https://github\.com/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
PATH_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./-]*\.lean$")
OPTION_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*$")

# Extra text rules for a proof that is placed inside someone else's file.
EXTRA_FORBIDDEN = [
    (r"\b(?:sorryAx|admit|stop)\b", "`admit`, `stop` and `sorryAx` are other spellings of `sorry`"),
    (r"#[A-Za-z_]", "commands starting with `#` are not allowed"),
    (
        r"\b(?:theorem|lemma|def|abbrev|instance|example|structure|inductive|class"
        r"|namespace|section|end|open|universe|variable|export|mutual|import"
        r"|deriving|noncomputable|private|protected|where|termination_by|decreasing_by)\b",
        "a proof may not start new declarations or commands",
    ),
]

DECL_RE = re.compile(
    r"^\s*(?:@\[[^\]]*\]\s*)*(?:(?:private|protected|noncomputable|nonrec)\s+)*"
    r"(theorem|lemma|def|abbrev|instance|example)\b\s*([^\s:({\[⦃]*)"
)
SCOPE_RE = re.compile(r"^\s*(namespace|section|mutual|end)\b[ \t]*(\S*)")
# Newer Lean versions print named errors, e.g. `error(lean.unknownIdentifier): ...`.
MSG_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<sev>info|warning|error)(?:\([^)]*\))?: (?P<msg>.*)$"
)
SORRY_MSG_RE = re.compile(r"declaration uses [`'‘]sorry[`'’]")


class TaskError(Exception):
    """The task itself cannot be used (not the submitter's fault)."""


def sh(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} seconds: {' '.join(cmd)}"
    return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()


def tail(text: str, n: int = 12) -> str:
    return "\n".join(text.splitlines()[-n:])


# --------------------------------------------------------------------------
# Getting the project
# --------------------------------------------------------------------------

def validate(task: dict) -> None:
    repo, loc = task["repo"], task["location"]
    if not ID_RE.match(task["id"]):
        raise TaskError("the task has an unexpected id")
    if repo["remote"] != "self" and not (REMOTE_RE.match(repo["remote"]) and COMMIT_RE.match(repo["commit"] or "")):
        raise TaskError("the task names an unexpected repository address or commit")
    if not PATH_RE.match(loc["path"]) or ".." in loc["path"]:
        raise TaskError("the task names an unexpected file path")


def prepare_project(task: dict, workdir: Path) -> Path:
    """Return a private copy of the project the task lives in."""
    repo = task["repo"]
    if repo["remote"] == "self":
        dest = workdir / "self"
        if not dest.exists():
            shutil.copytree(ROOT, dest, ignore=shutil.ignore_patterns(".git", ".lake", ".check-tmp"))
        return dest
    dest = workdir / (repo["remote"].rsplit("/", 1)[-1] + "-" + repo["commit"][:12])
    if dest.exists():
        return dest
    dest.mkdir(parents=True)
    for cmd in (
        ["git", "init", "-q"],
        ["git", "remote", "add", "origin", repo["remote"]],
        ["git", "fetch", "-q", "--depth", "1", "origin", repo["commit"]],
        ["git", "checkout", "-q", "FETCH_HEAD"],
    ):
        rc, out = sh(cmd, dest, 900)
        if rc != 0:
            raise TaskError("could not fetch the project:\n" + tail(out))
    manifest = dest / "lake-manifest.json"
    if manifest.is_file() and "mathlib" in manifest.read_text(encoding="utf-8", errors="replace").lower():
        print(f"  downloading the Mathlib build cache for {dest.name} ...", flush=True)
        rc, out = sh(["lake", "exe", "cache", "get"], dest, 2400)
        if rc != 0:
            print("  cache download failed, building from source instead:\n" + tail(out, 5), flush=True)
    return dest


def project_options(project: Path) -> list[str]:
    """`-D` arguments for the options a `lakefile.toml` sets, with `warn.sorry` forced on."""
    options: dict[str, object] = {}
    lakefile = project / "lakefile.toml"
    if lakefile.is_file():
        try:
            table = tomllib.loads(lakefile.read_text(encoding="utf-8")).get("leanOptions", {})
        except (tomllib.TOMLDecodeError, UnicodeDecodeError):
            table = {}

        def flatten(prefix: str, value: object) -> None:
            if isinstance(value, dict):
                for key, sub in value.items():
                    flatten(f"{prefix}.{key}" if prefix else str(key), sub)
            elif isinstance(value, (bool, int, str)):
                options[prefix] = value

        flatten("", table)
    options["warn.sorry"] = True
    args = []
    for key, value in options.items():
        text = str(value).lower() if isinstance(value, bool) else str(value)
        if OPTION_RE.match(key) and re.match(r"^[A-Za-z0-9_.+-]*$", text):
            args.append(f"-D{key}={text}")
    return args


# --------------------------------------------------------------------------
# Reading the file
# --------------------------------------------------------------------------

def find_declaration(lines: list[str], sorry_line: int) -> tuple[int, str, str]:
    """Line number, keyword and full name of the declaration around `sorry_line` (1-based)."""
    for i in range(sorry_line - 1, -1, -1):
        m = DECL_RE.match(lines[i])
        if m:
            break
    else:
        raise TaskError("found no declaration around the recorded position")
    name = m.group(2)
    scopes: list[tuple[str, str]] = []
    for line in lines[:i]:
        s = SCOPE_RE.match(line)
        if not s:
            continue
        if s.group(1) == "end":
            if scopes:
                scopes.pop()
        else:
            scopes.append((s.group(1), s.group(2)))
    if not name:
        full = ""
    elif name.startswith("_root_."):
        full = name[len("_root_."):]
    else:
        full = ".".join([n for kind, n in scopes if kind == "namespace" and n] + [name])
    return i + 1, m.group(1), full


def read_axioms(output: str, name: str) -> set[str] | None:
    """Axioms Lean reports for `name`; None if there is not exactly one report."""
    found = re.findall(
        r"'" + re.escape(name) + r"' (does not depend on any axioms|depends on axioms: \[([^\]]*)\])",
        output,
    )
    if len(found) != 1:
        return None
    return {a.strip() for a in found[0][1].split(",") if a.strip()}


def compile_text(project: Path, relpath: str, text: str, original: str, options: list[str]):
    """Let Lean check `text` in place of the file, then put the original back."""
    target = project / relpath
    target.write_text(text, encoding="utf-8")
    try:
        rc, out = sh(["lake", "env", "lean", *options, relpath], project, 1800)
    finally:
        target.write_text(original, encoding="utf-8")
    messages = []  # (line, column, severity, full text of the message)
    for line in out.splitlines():
        m = MSG_RE.match(line)
        if m:
            messages.append([int(m["line"]), int(m["col"]), m["sev"], m["msg"]])
        elif messages:
            messages[-1][3] += "\n" + line
    return rc, [tuple(m) for m in messages], out


def sorry_positions(messages) -> list[tuple[int, int]]:
    return sorted((l, c) for l, c, sev, msg in messages if sev == "warning" and SORRY_MSG_RE.search(msg))


def upstream_status(project: Path, task: dict, lines: list[str], decl_line: int) -> str:
    """Is the task still open in the project today? A text comparison, nothing more."""
    repo, relpath = task["repo"], task["location"]["path"]
    if repo["remote"] == "self":
        return "not applicable (test fixture)"
    rc, out = sh(["git", "ls-remote", "origin", "HEAD"], project, 120)
    head = out.split()[0] if rc == 0 and out.split() else ""
    if not COMMIT_RE.match(head):
        return "unknown (could not read the project's current state)"
    if head == repo["commit"]:
        return "still open (the recorded commit is the current one)"
    rc, out = sh(["git", "fetch", "-q", "--depth", "1", "origin", head], project, 900)
    if rc != 0:
        return "unknown (could not fetch the project's current state)"
    proc = subprocess.run(
        ["git", "show", f"FETCH_HEAD:{relpath}"], cwd=project, capture_output=True, text=True, errors="replace"
    )
    if proc.returncode != 0:
        return f"unknown (the file no longer exists at {head[:7]})"
    now = proc.stdout.split("\n")
    header = lines[decl_line - 1].strip()
    starts = [i for i, line in enumerate(now) if line.strip() == header]
    if len(starts) != 1:
        return f"unknown (the declaration was changed or moved by {head[:7]})"
    body = []
    for line in now[starts[0] + 1:]:
        if DECL_RE.match(line) or SCOPE_RE.match(line) or line.lstrip().startswith("/-"):
            break
        body.append(line)
    if re.search(r"\bsorry\b", now[starts[0]] + "\n" + "\n".join(body)):
        return f"still open at {head[:7]}"
    return f"closed in the project itself (no longer open at {head[:7]})"


def baseline(project: Path, task: dict) -> dict:
    """Check the untouched file and collect what the verdicts are compared against."""
    loc = task["location"]
    relpath = loc["path"]
    options = project_options(project)
    module = relpath[: -len(".lean")].replace("/", ".")
    print(f"  [{task['id']}] building {module} as it is ...", flush=True)
    build_rc, build_out = sh(["lake", "build", module], project, 3600)
    original = (project / relpath).read_text(encoding="utf-8")
    lines = original.split("\n")
    sl, sc, el, ec = loc["start_line"], loc["start_column"], loc["end_line"], loc["end_column"]
    if sl != el or not (1 <= sl <= len(lines)) or lines[sl - 1][sc:ec] != "sorry":
        raise TaskError("the recorded position does not hold a plain `sorry`")
    decl_line, _, name = find_declaration(lines, sl)

    suffix = f"\n\n#print axioms {name}\n" if name else ""
    rc, messages, out = compile_text(project, relpath, original + suffix, original, options)
    if suffix and any(sev == "error" and l > len(lines) for l, _, sev, _ in messages):
        suffix = ""  # the name could not be resolved: go on without the axiom comparison
        rc, messages, out = compile_text(project, relpath, original, original, options)
    if rc != 0 or any(sev == "error" for _, _, sev, _ in messages):
        detail = tail(out) if build_rc == 0 else tail(build_out) + "\n" + tail(out)
        raise TaskError("the original file does not compile:\n" + detail)

    sorries = sorry_positions(messages)
    own = [p for p in sorries if (decl_line, 0) <= p <= (sl, sc)]
    if not own:
        raise TaskError("Lean reports no `sorry` for the declaration at the recorded position")
    return {
        "original": original,
        "options": options,
        "suffix": suffix,
        "name": name,
        "target": own[-1],
        "sorries": sorries,
        "axioms": read_axioms(out, name) if suffix else None,
        "upstream": upstream_status(project, task, lines, decl_line),
    }


# --------------------------------------------------------------------------
# Judging a proof
# --------------------------------------------------------------------------

def lint_proof(raw: bytes) -> str | None:
    if len(raw) > MAX_BYTES:
        return f"the proof is larger than {MAX_BYTES} bytes"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return "the proof is not valid UTF-8 text"
    if not text.strip():
        return "the proof is empty"
    for pattern, reason in FORBIDDEN + EXTRA_FORBIDDEN:
        if re.search(pattern, text):
            return reason
    return None


def apply_proof(source: str, loc: dict, proof: str) -> tuple[str, int]:
    """Put the proof where the `sorry` is. Returns the new text and the number of added lines."""
    lines = source.split("\n")
    sl, sc, ec = loc["start_line"], loc["start_column"], loc["end_column"]
    proof_lines = [line.rstrip() for line in proof.strip("\n").split("\n")]
    indent = " " * sc
    new = [lines[sl - 1][:sc] + proof_lines[0]]
    new += [indent + line if line else line for line in proof_lines[1:]]
    new[-1] += lines[sl - 1][ec:]
    lines[sl - 1: sl] = new
    return "\n".join(lines), len(new) - 1


def judge(base: dict, loc: dict, added: int, rc: int, messages, out: str) -> tuple[bool, str]:
    errors = [(l, msg) for l, _, sev, msg in messages if sev == "error"]
    if errors:
        first = " ".join(errors[0][1].split())
        if len(first) > 300:
            first = first[:300] + " ..."
        return False, f"Lean reported an error at line {errors[0][0]}: {first}"
    if rc != 0:
        return False, "Lean failed:\n" + tail(out, 6)
    sl = loc["start_line"]
    target = base["target"]
    expected = sorted((l + added, c) if l > sl else (l, c) for l, c in base["sorries"] if (l, c) != target)
    now = sorry_positions(messages)
    if target in now:
        return False, (
            "the declaration still uses `sorry` "
            "(this prototype handles declarations with a single open proof)"
        )
    if now != expected:
        return False, "the other open proofs in the file changed"
    if base["axioms"] is None:
        return True, "accepted (without axiom comparison: the declaration's name could not be resolved)"
    after = read_axioms(out, base["name"])
    if after is None:
        return False, "could not read Lean's axiom report"
    extra = sorted(after - base["axioms"] - ALLOWED_AXIOMS)
    if extra:
        return False, "the proof relies on additional axioms: " + ", ".join(extra)
    if "sorryAx" in after:
        return True, "accepted; the declaration still relies on other open proofs of the project"
    return True, "accepted; the declaration relies only on " + (", ".join(sorted(after)) or "no axioms")


def main() -> int:
    cases = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    verdict_lines: list[str] = []
    task_lines: list[str] = []
    surprises = 0
    bases: dict[str, dict | TaskError] = {}
    projects: dict[str, Path] = {}
    with tempfile.TemporaryDirectory(prefix="proof-commons-") as tmp:
        for case in cases:
            task = json.loads((ROOT / case["task"]).read_text(encoding="utf-8"))
            tid = str(task.get("id", ""))
            proof_path = ROOT / case["proof"]
            if tid not in bases:
                try:
                    validate(task)
                    projects[tid] = prepare_project(task, Path(tmp))
                    bases[tid] = baseline(projects[tid], task)
                    task_lines.append(f"{tid}: {task.get('title', '')} | in the project today: {bases[tid]['upstream']}")
                except TaskError as err:
                    bases[tid] = err
                    task_lines.append(f"{tid}: {task.get('title', '')} | unusable: {err}")
            base = bases[tid]
            if isinstance(base, TaskError):
                verdict, message = "task-error", str(base).splitlines()[0]
            else:
                reason = lint_proof(proof_path.read_bytes())
                if reason:
                    ok, message = False, reason
                else:
                    loc = task["location"]
                    new_text, added = apply_proof(base["original"], loc, proof_path.read_text(encoding="utf-8"))
                    rc, messages, out = compile_text(
                        projects[tid], loc["path"], new_text + base["suffix"], base["original"], base["options"]
                    )
                    ok, message = judge(base, loc, added, rc, messages, out)
                    if not ok and case.get("expect", "report") == "report":
                        print(f"::group::Lean's output for {case['proof']}")
                        print("\n".join(out.splitlines()[:80]))
                        print("::endgroup::", flush=True)
                verdict = "accept" if ok else "reject"
            expect = case.get("expect", "report")
            flag = ""
            if expect in ("accept", "reject") and verdict != expect:
                surprises += 1
                flag = f"  <-- expected {expect}"
            line = f"{verdict.upper():10} {case['proof']} (task {tid}): {message}{flag}"
            print(line, flush=True)
            verdict_lines.append(line)

    report = "Tasks\n" + "\n".join(task_lines) + "\n\nVerdicts\n" + "\n".join(verdict_lines)
    print("\n" + report, flush=True)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write("### Check inside the original project\n\n```\n" + report + "\n```\n")
    return 1 if surprises else 0


if __name__ == "__main__":
    sys.exit(main())
