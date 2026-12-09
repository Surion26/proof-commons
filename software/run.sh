#!/usr/bin/env bash
# Software test: translate a real Rust library into Lean, generate one task
# per function ("never fails") and count how the tasks stand.
#
# Every step reports what happened and the script goes on, so that one run
# shows as much as possible. At the end it fails if anything differs from
# what the repository records (translation, task files, outcome).
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/target.env"
WORK="${RUNNER_TEMP:-/tmp}/software-test"
rm -rf "$WORK" && mkdir -p "$WORK"
SUMMARY="${GITHUB_STEP_SUMMARY:-/dev/null}"
note() { echo "$*"; echo "$*" >> "$SUMMARY"; }

echo "::group::1. Fetch the translator ($AENEAS_TAG)"
cd "$WORK"
curl -fsSL -o aeneas.tar.gz \
  "https://github.com/AeneasVerif/aeneas/releases/download/$AENEAS_TAG/aeneas-linux-x86_64.tar.gz"
echo "download exit code: $?"
mkdir -p aeneas && tar -xzf aeneas.tar.gz -C aeneas
ls -la aeneas
find aeneas -maxdepth 2 -not -path '*/backends/*' | head -60
AENEAS_BIN="$(find "$WORK/aeneas" -maxdepth 2 -type f -name aeneas | head -1)"
CHARON_BIN="$(find "$WORK/aeneas" -maxdepth 3 -type f -name charon | head -1)"
echo "aeneas binary: $AENEAS_BIN"
echo "charon binary: $CHARON_BIN"
"$AENEAS_BIN" -version
echo "::endgroup::"

echo "::group::2. Fetch the Rust library ($CRATE_NAME @ ${CRATE_COMMIT:0:7})"
mkdir -p "$WORK/crate" && cd "$WORK/crate"
git init -q && git remote add origin "$CRATE_REPO"
git fetch -q --depth 1 origin "$CRATE_COMMIT" && git checkout -q FETCH_HEAD
git log -1 --format='%H %ad' --date=short
# Build without the optional `std` feature, as the Rust standard library
# itself does when it uses this crate.
sed -i 's/^default = \["std"\]/default = []/' Cargo.toml
grep -n '^default' Cargo.toml
echo "::endgroup::"

echo "::group::3. Rust -> LLBC (Charon)"
rustup --version
"$CHARON_BIN" --help | head -40
( cd "$WORK/crate" && PATH="$(dirname "$CHARON_BIN"):$PATH" "$CHARON_BIN" cargo --preset=aeneas )
echo "charon exit code: $?"
ls -la "$WORK/crate" | head -30
LLBC="$(find "$WORK/crate" -maxdepth 2 -name '*.llbc' | head -1)"
echo "llbc file: $LLBC"
echo "::endgroup::"

echo "::group::4. LLBC -> Lean (Aeneas)"
"$AENEAS_BIN" --help 2>&1 | head -120
mkdir -p "$WORK/out"
if [ -n "$LLBC" ]; then
  "$AENEAS_BIN" -backend lean "$LLBC" -dest "$WORK/out"
  echo "aeneas exit code: $?"
fi
find "$WORK/out" -type f | head -40
echo "::endgroup::"

for f in $(find "$WORK/out" -type f -name '*.lean' | sort); do
  echo "::group::Generated file ${f#"$WORK/out/"} ($(wc -l < "$f") lines)"
  cat "$f"
  echo "::endgroup::"
done

LEAN_DIR="$HERE/lean"
GENERATED="$WORK/out/Adler2.lean"

echo "::group::5. Is the translation reproducible?"
# The repository holds the translation from an earlier run. A fresh
# translation of the same pinned source must give the same file.
if cmp -s "$GENERATED" "$LEAN_DIR/Adler2.lean"; then
  REPRO="identical to the file in the repository"
else
  REPRO="DIFFERENT from the file in the repository"
  diff -u "$LEAN_DIR/Adler2.lean" "$GENERATED" | head -60
fi
echo "fresh translation: $REPRO"
echo "exact copy of the fresh translation (gzip + base64):"
gzip -9 -c "$GENERATED" | base64 -w 0; echo
echo "::endgroup::"

echo "::group::6. Generate the tasks"
python3 "$HERE/gen_tasks.py" "$GENERATED" "$WORK/gen"
TASKS_SAME=yes
for f in Tasks.lean Auto.lean tasks.json; do
  cmp -s "$WORK/gen/$f" "$LEAN_DIR/$f" || { TASKS_SAME=no; diff -u "$LEAN_DIR/$f" "$WORK/gen/$f" | head -30; }
done
echo "generated task files identical to the repository: $TASKS_SAME"
# From here on, Lean checks what was generated in this run.
cp "$GENERATED" "$WORK/gen/Tasks.lean" "$WORK/gen/Auto.lean" "$WORK/gen/tasks.json" "$LEAN_DIR/"
echo "::endgroup::"

echo "::group::7. Build the translation and the task statements"
cd "$LEAN_DIR"
[ -f lake-manifest.json ] || { time lake update 2>&1 | tail -5; }
echo "lake-manifest.json (gzip + base64):"
gzip -9 -c lake-manifest.json | base64 -w 0; echo
time lake exe cache get 2>&1 | tail -3
time lake build 2>&1 | tail -15
BUILD=${PIPESTATUS[0]}
echo "lake build exit code: $BUILD"
echo "::endgroup::"

python3 "$HERE/classify.py" "$LEAN_DIR" "$HERE/expected.json"
OUTCOME=$?

note ""
note "- translator: $AENEAS_TAG; library: $CRATE_NAME @ ${CRATE_COMMIT:0:7}"
note "- fresh translation: $REPRO"
note "- task files identical to the repository: $TASKS_SAME"
note "- Lean build of translation and statements: exit code $BUILD"

# The run fails if anything differs from what the repository records.
FAIL=0
[ "$REPRO" = "identical to the file in the repository" ] || FAIL=1
[ "$TASKS_SAME" = yes ] || FAIL=1
[ "$BUILD" = 0 ] || FAIL=1
[ "$OUTCOME" = 0 ] || FAIL=1
exit $FAIL
