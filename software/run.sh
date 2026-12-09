#!/usr/bin/env bash
# Software test, step 1: translate a real Rust library into Lean.
#
# Exploratory: every step reports what happened and the script goes on, so
# that one run shows as much as possible. It ends with exit code 0.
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

echo "::group::5. Let Lean check the translation"
cp -r "$HERE/lean" "$WORK/lean"
find "$WORK/out" -type f -name '*.lean' -exec cp {} "$WORK/lean/" \;
cd "$WORK/lean"
ls -la
time lake update 2>&1 | tail -20
time lake exe cache get 2>&1 | tail -5
time lake build 2>&1 | tail -60
echo "lake build exit code: ${PIPESTATUS[0]}"
echo "::endgroup::"

note "### Software test, step 1"
note "- translator: $AENEAS_TAG"
note "- library: $CRATE_NAME @ ${CRATE_COMMIT:0:7}"
note "- generated Lean files: $(find "$WORK/out" -type f -name '*.lean' | wc -l)"
note "- definitions in them: $(cat "$WORK"/out/*.lean 2>/dev/null | grep -c '^def \|^noncomputable def ')"
exit 0
