# Software test: tasks generated from a real Rust library

Open proofs in Lean projects are a finite pool that belongs to others. This
experiment tests a second source of tasks: statements that are generated
mechanically from freely available software, without anyone writing a
specification and without asking anyone.

## What it does

1. Fetches the Rust library [`adler2`](https://github.com/oyvindln/adler2)
   (Adler-32 checksum, 442 lines, no `unsafe`) at a pinned commit.
2. Translates it into Lean with [Charon and Aeneas](https://github.com/AeneasVerif/aeneas)
   (pinned nightly build) and checks that the result is the file
   `lean/Adler2.lean` in this repository, byte for byte.
3. Generates one task per Rust function (`gen_tasks.py`): "this function
   never fails", meaning that for all inputs it returns a value, without
   panic, overflow, out-of-bounds access or endless loop. A task is settled by
   a proof of the statement or of its negation.
4. Runs the same fixed automatic proof attempt on every task (`lean/Auto.lean`)
   and checks the hand-written proofs (`lean/Settled.lean`).
5. Compares the Lean model with the checksums that the Rust library's own
   tests expect (`lean/Sanity.lean`).

The workflow "Software test (experimental)" runs all of this and fails if
anything differs from what the repository records (`expected.json`).

## Result

All 16 functions of the library were translated, and Lean accepts the
translation. From them, 16 tasks were generated:

| State | Tasks | Which |
|---|---|---|
| proved by the fixed automatic attempt | 8 | `new`, `default`, `from_checksum`, `checksum`, `finish`, `fmt`, two `clone` |
| refuted by a hand-written counterexample | 4 | the internal helpers `from`, `add_assign`, `mul_assign`, `rem_assign` |
| open | 4 | `compute` and the three functions that only call it |

The four open tasks come down to one hard proof: the checksum loop never
overflows. Nobody has attempted it here.

## Survey: the 50 most used libraries

How large is the pool that software could supply? `survey.py` runs the same
translation on the 50 most downloaded libraries of crates.io (list in
`survey/crates.txt`), with the same settings for all, and counts the
functions whose translation Lean accepts. Details in
[`survey/RESULT.md`](survey/RESULT.md).

- For 26 of the 50 libraries the translator stopped without output, 2 could
  not be read at all, 22 gave Lean code. No library with functions went
  through without errors.
- Lean accepts the translation of 1,615 of about 25,700 functions: 6 %.
  In the 22 libraries with output alone it is 37 %.
- Of the 1,615, 813 are methods of trait implementations (much of it
  generated code such as `clone` and `fmt`), 219 are closures, 583 are
  ordinary functions and methods.

The 6 % are a lower bound: one unsupported item stops a whole library, and
translating function by function would save more. Either way, what software
can supply today is set by what the translation tool covers, not by how much
software exists.

## What this does not show

- One small library is not "software". Aeneas covers a subset of safe Rust;
  how much real code it translates has not been measured here.
- Overflow counts as failure, as in a Rust debug build. A release build
  wraps around silently instead.
- Functions that call the standard library are checked against the models
  of it that the Aeneas library contains, not against its real code.
- The four refuted functions are internal helpers. They can fail on their
  own, but the library never calls them with such inputs. A statement over
  all inputs is too strong for helpers.
- Half of the tasks fall to a fixed script. Such tasks are not work.
- Whether anyone wants these proofs is a separate question.
