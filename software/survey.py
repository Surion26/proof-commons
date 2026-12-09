#!/usr/bin/env python3
"""Survey: how much of the most used Rust libraries can be translated to Lean?

For every library of the list (the most downloaded crates on crates.io):
fetch the published source, run Charon and Aeneas with default settings,
and record what came out. Nothing is tuned per library. The only option
beyond the defaults is Aeneas' `-filter-trait-methods`, which the tool offers
for standard-library traits that its Lean model covers only in part.

A function counts as translated only if Lean accepts its definition: no
error inside it, no `sorry`, not replaced by an axiom.

Usage (from the repository root, in the GitHub workflow):
    python3 software/survey.py
"""

from __future__ import annotations

import io
import json
import os
import re
import resource
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_tasks  # noqa: E402

UA = "proof-commons survey (https://github.com/Surion26/proof-commons)"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
PROGRESS = re.compile(r"Translated transparent functions:\s*\[[^\]]*\]\s*(\d+)/(\d+)")


def env_file(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


MEMORY_LIMIT = 10 * 1024**3  # per process; a tool that needs more fails instead of taking the machine down


def limit_memory() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))


def run(cmd: list[str], cwd: Path, timeout: int, env: dict | None = None, limited: bool = False) -> tuple[int, str, float]:
    start = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env, errors="replace",
                           preexec_fn=limit_memory if limited else None)
        rc, out = p.returncode, p.stdout + "\n" + p.stderr
    except subprocess.TimeoutExpired as e:
        rc = 124
        out = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")) + "\n(timed out)"
    return rc, ANSI.sub("", out), time.time() - start


def tail(text: str, n: int) -> str:
    lines = [l for l in text.replace("\r", "\n").splitlines() if l.strip()]
    return "\n".join(lines[-n:])


FUN_DOC = re.compile(r"^/-- \[(.+)\]:\s*$")
LEAN_ERROR = re.compile(r"(?m)^SurveyTmp\.lean:(\d+):\d+: error")
FN_LINE = re.compile(r"(?:pub(?:\([^)]*\))? )?(?:unsafe )?(?:const )?(?:async )?(?:extern \S+ )?fn\b")


def charon_functions(pretty: str, crate: str) -> int:
    """Functions of the crate itself in Charon's printed output."""
    lines, count = pretty.splitlines(), 0
    for i, line in enumerate(lines):
        if not line.startswith("// Full name: " + crate + "::"):
            continue
        for nxt in lines[i + 1 : i + 10]:
            t = nxt.lstrip()
            if not t or t.startswith(("#[", "//")):
                continue
            if FN_LINE.match(t):
                count += 1
            break
    return count


def lean_functions(lean_text: str, error_lines: list[int], crate: str) -> list[dict]:
    """The Rust functions in a generated Lean file, each with what Lean made of it.

    `local`: the function belongs to the library itself (the file also holds
    functions of its dependencies). `ok`: Lean accepts the definition, with no
    error inside it, no `sorry`, and not replaced by an axiom. `can_fail`: the
    return type is a `Result`, so "never fails" is a statement to settle.
    """
    lines = lean_text.split("\n")
    starts = [i for i, l in enumerate(lines) if l.startswith("/--") or l.startswith("end ")]
    out = []
    for n, i in enumerate(starts):
        m = FUN_DOC.match(lines[i])
        if not m:
            continue
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        body = "\n".join(lines[i:end])
        header = body[body.find("-/") + 2 :]
        header = " ".join(header.split(":=")[0].split())
        opaque = bool(re.search(r"(?m)^(?:noncomputable )?(?:axiom|opaque)\b", body))
        ok = not opaque and not re.search(r"\bsorry\b", body) and not any(i < e <= end for e in error_lines)
        out.append({
            "path": m.group(1),
            "local": m.group(1).startswith(crate + "::"),
            "ok": ok,
            "can_fail": bool(re.search(r":\s*Result\b[^:]*$", header)),
        })
    return out


def group(title: str, text: str) -> None:
    print(f"::group::{title}")
    print(text)
    print("::endgroup::", flush=True)


def main() -> int:
    target = env_file(HERE / "target.env")
    params = env_file(HERE / "survey" / "params.env")
    limit = int(params.get("LIMIT", "0"))
    step_timeout = int(params.get("STEP_TIMEOUT", "900"))
    run_lean = params.get("RUN_LEAN", "1") == "1"
    work = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "survey"
    work.mkdir(parents=True, exist_ok=True)
    lean_dir = HERE / "lean"

    # 1. the translator (same pinned build as the adler2 test)
    tag = target["AENEAS_TAG"]
    tool = work / "aeneas"
    tool.mkdir(exist_ok=True)
    data = fetch(f"https://github.com/AeneasVerif/aeneas/releases/download/{tag}/aeneas-linux-x86_64.tar.gz")
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        tf.extractall(tool, filter="tar")
    aeneas, charon = str(tool / "aeneas"), str(tool / "charon")
    env = dict(os.environ, PATH=f"{tool}:{os.environ['PATH']}")
    print("translator:", run([aeneas, "-version"], work, 60)[1].strip())
    group("charon cargo --help", run([charon, "cargo", "--help"], work, 60, env)[1])

    # 2. the list of libraries
    listed = HERE / "survey" / "crates.txt"
    if listed.is_file() and listed.read_text().strip():
        rows = [l.split() for l in listed.read_text().splitlines() if l.strip() and not l.startswith("#")]
        print(f"using the recorded list ({len(rows)} libraries)")
    else:
        top = json.loads(fetch("https://crates.io/api/v1/crates?sort=downloads&per_page=50"))
        rows = [[c["name"], c.get("max_stable_version") or c["max_version"], str(c["downloads"])] for c in top["crates"]]
        summary = json.loads(fetch("https://crates.io/api/v1/summary"))
        print("crates.io in total:", summary.get("num_crates"), "libraries,", summary.get("num_downloads"), "downloads")
        group("The 50 most downloaded libraries, fetched now (name version downloads)",
              "\n".join(" ".join(r) for r in rows))
    if limit:
        rows = rows[:limit]
    # The library of the first test, as a control for the counting. Not part of the totals.
    rows = [[target["CRATE_NAME"], "2.0.1", "0"]] + rows

    if run_lean:
        rc, out, t = run(["lake", "exe", "cache", "get"], lean_dir, 1800)
        rc, out, t = run(["lake", "build", "Adler2"], lean_dir, 3600)
        print(f"Lean library ready: exit code {rc} after {t:.0f} s")

    results = []
    for name, version, downloads in rows:
        if results:  # the previous library's result, so that a partial run still tells something
            print("RESULT " + json.dumps(results[-1], separators=(",", ":")), flush=True)
        r = {"name": name, "version": version, "downloads": int(downloads)}
        if name == target["CRATE_NAME"]:
            r["control"] = True
        results.append(r)
        d = work / "crates" / name
        d.mkdir(parents=True, exist_ok=True)
        log = [f"{name} {version}"]
        try:
            blob = fetch(f"https://static.crates.io/crates/{name}/{name}-{version}.crate")
            with tarfile.open(fileobj=io.BytesIO(blob)) as tf:
                tf.extractall(d, filter="data")
        except Exception as e:  # noqa: BLE001
            r["stage"] = "download failed"
            log.append(f"download failed: {e}")
            group(f"{name}: download failed", "\n".join(log))
            continue
        src = d / f"{name}-{version}"
        rust_lines = sum(len(p.read_text(errors="replace").splitlines()) for p in src.rglob("*.rs"))
        r["rust_lines"] = rust_lines

        # Rust -> LLBC
        print(f"[{name}] charon ...", flush=True)
        rc, out, t = run([charon, "cargo", "--preset=aeneas"], src, step_timeout, env, limited=True)
        r["charon_rc"], r["charon_s"] = rc, round(t)
        log += [f"--- charon: exit code {rc}, {t:.0f} s", tail(out, 12)]
        llbc = sorted(src.glob("*.llbc"))
        if not llbc:
            r["stage"] = "no LLBC from Charon"
            group(f"{name}: no LLBC from Charon", "\n".join(log))
            continue
        rc, pretty, t = run([charon, "pretty-print", str(llbc[0])], src, 600, env, limited=True)
        r["functions_in_crate"] = charon_functions(pretty, name.replace("-", "_"))

        # LLBC -> Lean
        outdir = d / "lean"
        print(f"[{name}] aeneas ...", flush=True)
        rc, out, t = run([aeneas, "-backend", "lean", str(llbc[0]), "-dest", str(outdir), "-emit-json",
                          "-filter-trait-methods"], src, step_timeout, limited=True)
        r["aeneas_rc"], r["aeneas_s"] = rc, round(t)
        m = PROGRESS.findall(out)
        if m:
            r["functions_seen"] = int(m[-1][1])
        r["aeneas_error_lines"] = len(re.findall(r"(?m)^\[?\s*Error", out))
        log += [f"--- aeneas: exit code {rc}, {t:.0f} s", tail(out, 14)]
        lean_files = sorted(outdir.rglob("*.lean")) if outdir.is_dir() else []
        r["lean_files"] = [str(p.relative_to(outdir)) for p in lean_files]
        if not lean_files:
            r["stage"] = "no Lean file from Aeneas"
            group(f"{name}: no Lean file from Aeneas", "\n".join(log))
            continue
        text = "\n".join(p.read_text(errors="replace") for p in lean_files)
        r["lean_lines"] = len(text.splitlines())
        r["sorry_in_lean"] = len(re.findall(r"\bsorry\b", text))
        r["axioms_in_lean"] = len(re.findall(r"(?m)^(?:noncomputable )?axiom\b", text))
        manifest = outdir / "translation.json"
        if manifest.is_file():
            try:
                mj = json.loads(manifest.read_text())
                log.append("translation.json keys: " + ", ".join(f"{k}:{len(v) if isinstance(v, list) else v}" for k, v in mj.items()))
                funs = [f for f in mj.get("functions", []) if f.get("is_local") and not f.get("loop")]
                r["local_functions"] = len(funs)
                r["local_opaque"] = sum(1 for f in funs if f.get("is_opaque"))
                r["local_can_fail"] = sum(1 for f in funs if f.get("can_fail") and not f.get("is_opaque"))
            except Exception as e:  # noqa: BLE001
                log.append(f"translation.json unreadable: {e}")
        # tasks, generated exactly as in the adler2 test
        tasks = 0
        for p in lean_files:
            try:
                tasks += len(gen_tasks.parse(p.read_text(errors="replace"))[1])
            except Exception as e:  # noqa: BLE001
                log.append(f"task generation failed on {p.name}: {e}")
        r["tasks"] = tasks

        # does Lean accept the translation?
        if run_lean and len(lean_files) == 1:
            tmp = lean_dir / "SurveyTmp.lean"
            tmp.write_text(lean_files[0].read_text(errors="replace"))
            print(f"[{name}] lean ...", flush=True)
            rc, out, t = run(["lake", "env", "lean", "SurveyTmp.lean"], lean_dir, step_timeout)
            tmp.unlink(missing_ok=True)
            error_lines = [int(x) for x in LEAN_ERROR.findall(out)]
            errors = len(error_lines)
            r["lean_rc"], r["lean_s"], r["lean_errors"] = rc, round(t), errors
            if rc != 124:
                funs = lean_functions(lean_files[0].read_text(errors="replace"), error_lines, name.replace("-", "_"))
                local = [f for f in funs if f["local"]]
                r["functions_in_lean"] = len(funs)
                r["local_in_lean"] = len(local)
                r["functions_accepted"] = sum(1 for f in local if f["ok"])
                r["tasks_accepted"] = sum(1 for f in local if f["ok"] and f["can_fail"])
                r["dependency_functions_accepted"] = sum(1 for f in funs if f["ok"] and not f["local"])
                print("FUNS " + json.dumps({"name": name, "funs": [[f["path"], int(f["local"]), int(f["ok"]), int(f["can_fail"])] for f in funs]},
                                           separators=(",", ":")), flush=True)
            log += [f"--- lean: exit code {rc}, {errors} errors, {t:.0f} s",
                    "\n".join([l for l in out.splitlines() if ": error" in l][:8])]
        elif run_lean:
            log.append(f"--- lean: skipped, {len(lean_files)} files")
        r["stage"] = "translated"
        group(f"{name}: translated ({r.get('local_functions', '?')} functions, {tasks} tasks)", "\n".join(log))

    # report
    head = "| Library | Rust lines | Functions | Translator | Accepted by Lean | Tasks |"
    table = [head, "|---|---|---|---|---|---|"]
    tot = {"libs": 0, "fun": 0, "ok": 0, "tasks": 0, "produced": 0, "clean": 0}
    for r in results:
        control = r.get("control", False)
        if r.get("stage") != "translated":
            tr = r.get("stage", "-")
            if "aeneas_rc" in r:
                tr = f"stopped (exit code {r['aeneas_rc']})"
        else:
            tr = "ok" if r.get("aeneas_rc") == 0 else f"with errors (exit code {r.get('aeneas_rc')})"
        acc = r.get("functions_accepted", 0)
        table.append(
            f"| {r['name']} {r['version']}{' (control)' if control else ''} | {r.get('rust_lines', '-')} "
            f"| {r.get('functions_in_crate', '-')} | {tr} | {acc} | {r.get('tasks_accepted', 0)} |"
        )
        if not control:
            tot["libs"] += 1
            tot["fun"] += r.get("functions_in_crate", 0)
            tot["ok"] += acc
            tot["tasks"] += r.get("tasks_accepted", 0)
            tot["produced"] += 1 if r.get("stage") == "translated" else 0
            tot["clean"] += 1 if r.get("stage") == "translated" and r.get("lean_rc") == 0 else 0
    table += ["", f"{tot['libs']} libraries: the translator produced Lean code for {tot['produced']}, "
              f"Lean accepts all of it for {tot['clean']}.",
              f"{tot['fun']} functions in these libraries; Lean accepts the translation of {tot['ok']}; "
              f"{tot['tasks']} of those can fail and give a task."]
    text = "\n".join(table)
    print(text)
    print("SURVEY-JSON-BEGIN")
    print(json.dumps(results, separators=(",", ":")))
    print("SURVEY-JSON-END", flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("### Survey\n\n" + text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
