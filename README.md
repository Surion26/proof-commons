# proof-commons

A public collection of machine-checked proofs that two versions of a small
program always give the same result.

This repository is a **prototype**. It tests one workflow: anyone can submit a
proof, a program checks it automatically, and accepted proofs are collected in
public. Nothing beyond this repository exists.

## How it works

1. **Pick a task.** Every file in [`ProofCommons/Tasks/`](ProofCommons/Tasks)
   defines an old version `v1`, a new version `v2`, and a claim called
   `Statement` that says both versions agree. The
   [scoreboard](SCOREBOARD.md) shows which tasks are still open.
2. **Write a proof in [Lean 4](https://lean-lang.org).** You can try it in the
   browser at [live.lean-lang.org](https://live.lean-lang.org): paste the task
   file, then your theorem below it, without the `import` line.
3. **Open a pull request** that adds one file per task you solved:
   `solutions/TNN/<your-GitHub-user-name>.lean`
4. **The check runs automatically** and answers yes or no. There is no jury.
5. **Accepted proofs are merged** and appear on the scoreboard.

## What a solution looks like

[`solutions/T00/Surion26.lean`](solutions/T00/Surion26.lean) is a worked
example for the tutorial task:

```lean
import ProofCommons.Tasks.T00

theorem solution : T00.Statement := by
  intro x
  unfold T00.v1 T00.v2
  omega
```

The first line imports the task. The theorem must be called `solution` and
must prove exactly `TNN.Statement`. Helper theorems and definitions above it
are fine.

## Rules

- **The same rules apply to everyone**, including the maintainers.
- **The first valid proof of a task earns its points.** Pull requests are
  merged in the order they were opened, as soon as their checks are green.
  Later valid proofs are listed but earn no points.
- **Points are a plain counter.** They have no monetary value and will never
  be converted into anything.
- **The maintainer who wrote the tasks knows the solutions and does not
  compete.** T00 is a worked example worth 0 points.
- **Everything is public**: tasks, rules, the checker and every accepted proof.

## What the checker accepts

A solution is accepted when all of the following hold:

- Lean 4 (the version in [`lean-toolchain`](lean-toolchain)) checks the file
  without errors, using only Lean's core library.
- `theorem solution` proves the task's `Statement`, which a solution cannot
  change.
- The proof relies on no axioms beyond Lean's three standard ones (`propext`,
  `Classical.choice`, `Quot.sound`). In particular `sorry` is rejected.
- The file follows a few text rules that block known tricks: one `import`
  line, `--` comments only, no commands starting with `#`, no `set_option`,
  no attributes, no new syntax or macros. The full list is at the top of
  [`scripts/check.py`](scripts/check.py).
- The pull request touches nothing except your own solution files. A second
  check, shown as "Submission guard" on the pull request, verifies this.

To run the check yourself, install Lean, then run `lake build` followed by
`python3 scripts/check.py`.

## Experimental: real tasks, checked inside their original project

The eleven tasks above were written for this prototype. Real tasks would come
from elsewhere: open proofs (`sorry`) in public Lean projects. For those, a
proof only counts if it holds inside the project it belongs to, with that
project's own definitions and imports.

`scripts/verify_in_project.py` does this check. It fetches the project at a
fixed commit, puts the submitted text in place of the `sorry` and lets Lean
check the file again. It accepts only if

- Lean reports no error,
- the declaration no longer uses `sorry`,
- the declaration relies on no axioms it did not rely on before
  (apart from the three standard ones),
- every other open proof in the file is still there, unchanged.

It also reports whether the task is still open in the project today.

`real/selftest.json` lists control cases with a known outcome (a right proof,
a wrong proof, `sorry` under another name, a shortcut through an axiom, an
attempt to start a new declaration) and two tasks from a real project. The
workflow "Verify in original project (experimental)" runs them.

What the first runs showed (FormalBook, chapter 8, at the commit recorded in
the SorryDB dataset):

- The two-line proof that Lean accepts on its own, with all of Mathlib
  imported, is rejected inside the project: the lemmas it uses are not
  visible from the task's file (`R1-a`, `R1-b`).
- A longer proof that uses only what that file can see is accepted (`R1-c`).
- Both tasks were closed in the project itself a few weeks after the dataset
  snapshot. A list of open tasks goes stale: before any reward, a task has to
  be compared with the project's current state.

Known limits: only declarations with a single open proof; options are read
from a `lakefile.toml` only; "still open today" is a text comparison; no
points are given for these tasks.

## Experimental: tasks generated from real software

A second experiment generates tasks mechanically from a real Rust library,
without anyone writing a specification: for every function, "this function
never fails". See [`software/README.md`](software/README.md) for what it does,
the result and what it does not show.

## Limits of this prototype

- The checker has not been audited. If you find a way to get a wrong proof
  accepted, please open an issue: finding a loophole is a contribution.
- A proof shows that `v2` behaves like `v1`. It does not show that `v1` was
  right in the first place.
- Merging is still a manual click by a maintainer. A submission is merged
  only when both "Check all solutions" and "Submission guard" are green.

## License

Everything in this repository is licensed under the
[Apache License 2.0](LICENSE). Proofs submitted through a pull request are
contributions under the same license (section 5 of the license), so anyone
may reuse them.
