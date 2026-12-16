#!/usr/bin/env bash

# SPDX-FileCopyrightText: Copyright (C) 2021-2026 Software Radio Systems Limited
# SPDX-License-Identifier: BSD-3-Clause-Open-MPI

# Validate a guidelines review's edits: format them, build what they touch, run the tests that cover them.
#
#   validate.sh <results-dir>
#
# The edited files are the tree's C/C++ changes since the baseline setup.sh recorded, out-of-scope files included.
#   format  diff scope: clang-format-diff-21 over the lines changed since the merge-base in the edited files;
#           other scopes: clang-format-21 over the edited files whole. $CLANG_FORMAT / $CLANG_FORMAT_DIFF override.
#   build   the CMake targets of every edited source file and of every source file that includes an edited header
#           (`cmake --build`, so any generator works).
#   test    ctest over the tests run by the test executables among those targets.
#   style   the lines added since the baseline are searched for violations a regular expression finds (`const` on a
#           local of value type, `\param` without a direction): fixers write code no reviewer read.
# Writes <results-dir>/validation/{format,style,designated,build,test}.log and summary.md (the report's Validation row).
# Exits 1 when formatting, the build or a test fails.

set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib.sh
source "${here}/lib.sh"

[[ $# -eq 1 ]] || die "usage: validate.sh <results-dir>"
d=$(cd "$1" && pwd) || die "no results directory $1"
load_review "${d}"

out="${d}/validation"
mkdir -p "${out}"
db="${BUILD}/compile_commands.json"
[[ -f ${db} ]] || die "no ${db}; tool_checks.py configures the build tree"
command -v jq >/dev/null || die "jq not found"
cd "${REPO}"

clang_format=${CLANG_FORMAT:-clang-format-21}
clang_format_diff=${CLANG_FORMAT_DIFF:-clang-format-diff-21}

# The report's row, also printed; returns 1 for a failure.
finish() {
    local result=$1
    shift
    {
        printf '| Validation (build + tests) | %s | – | – |\n\n' "${result}"
        printf '%s\n' "$@"
    } | tee "${out}/summary.md"
    printf '\nwritten: %s/summary.md\n' "${out}"
    [[ ${result} != failed* ]]
}

as_json() { jq -R . | jq -s .; }

idx=$(worktree_index)
trap 'rm -f "${idx}"' EXIT

mapfile -t edited < <(GIT_INDEX_FILE=${idx} git diff --cached --name-only --diff-filter=d "${BASELINE}" |
    grep -E "${CPP_RE}" || true)
if [[ ${#edited[@]} -eq 0 ]]; then
    finish "ok: no C/C++ file edited"
    exit
fi

# --- format ----------------------------------------------------------------------------------------------------------

before=$(sha1sum -- "${edited[@]}")
if [[ ${MODE} == diff ]]; then
    # The throwaway index holds the whole tree, so new files are in the diff too.
    printf '$ git diff -U0 %s -- <edited files> | %s -p1 -i\n' "${MERGE_BASE}" "${clang_format_diff}" > "${out}/format.log"
    GIT_INDEX_FILE=${idx} git diff --cached -U0 --no-color "${MERGE_BASE}" -- "${edited[@]}" |
        "${clang_format_diff}" -p1 -i >> "${out}/format.log" 2>&1 ||
        { finish "failed: formatting, see validation/format.log"; exit 1; }
else
    printf '$ %s -i <edited files>\n' "${clang_format}" > "${out}/format.log"
    "${clang_format}" -i -- "${edited[@]}" >> "${out}/format.log" 2>&1 ||
        { finish "failed: formatting, see validation/format.log"; exit 1; }
fi
mapfile -t formatted < <(diff <(printf '%s\n' "${before}") <(sha1sum -- "${edited[@]}") | sed -n 's/^> [0-9a-f]*  //p')

# --- style -----------------------------------------------------------------------------------------------------------

# Violations a regular expression finds, in the lines added since the baseline. Fixers write code that no reviewer
# read, so these are the rules their fixes most often break. Data members declared `const T x = ...;` match the first
# pattern too; they are fine, so reword or restructure them rather than ignore the check.
git_added() {
    GIT_INDEX_FILE=${idx} git diff --cached -U0 --no-color "${BASELINE}" -- "${edited[@]}" | awk '
        /^\+\+\+ /      { file = substr($2, 3); next }
        /^@@/            { split($3, a, ","); n = substr(a[1], 2) - 1; next }
        /^\+/            { n++; print file ":" n ":" substr($0, 2) }'
}
{
    printf '# lines added since the baseline that break a rule of the code guide\n'
    git_added | grep -E ':[[:space:]]+const[[:space:]]+(bool|int|unsigned|float|double|size_t|u?int(8|16|32|64)_t|auto)[[:space:]]+[A-Za-z_][A-Za-z_0-9]*[[:space:]]*(=|\{)' |
        sed 's/$/   <- const on a local of value type (5_recommendations § Const Correctness)/' || true
    git_added | grep -E '\\param[[:space:]]+[A-Za-z_]' |
        sed 's/$/   <- \\param without a direction (5_recommendations § Function signatures)/' || true
} > "${out}/style.log"
if [[ $(wc -l < "${out}/style.log") -gt 1 ]]; then
    cat "${out}/style.log" >&2
    finish "failed: style check, see validation/style.log"
    exit 1
fi

# Candidates for 3_style_aspects_high_level § Use of designated initializers: a local declared without an
# initializer and then assigned member by member. Types with constructors (exempt in the guide) also match, so this
# is a list to resolve, not a failure.
git_added | awk '
    BEGIN { FS = ":" }
    { file = $1; line = $2; text = $0; sub(/^[^:]*:[^:]*:/, "", text) }
    text ~ /^[[:space:]]+[A-Za-z_][A-Za-z_0-9:<>, ]*[[:space:]&*]+[a-z_][a-z_0-9]*;[[:space:]]*$/ {
        name = text; sub(/;[[:space:]]*$/, "", name); sub(/.*[[:space:]&*]/, "", name)
        decl[file SUBSEP name] = line; next }
    { for (k in decl) { split(k, p, SUBSEP)
        if (p[1] == file && text ~ ("^[[:space:]]+" p[2] "\\.[A-Za-z_0-9.]+[[:space:]]*=[^=]")) {
            print file ":" decl[k] ": `" p[2] "` is default-constructed, then assigned member by member (line " line ")"
            delete decl[k] } } }' > "${out}/designated.log"
if [[ -s "${out}/designated.log" ]]; then
    echo "designated-initializer candidates: $(wc -l < "${out}/designated.log") (see validation/designated.log)" >&2
fi

# --- build -----------------------------------------------------------------------------------------------------------

# Translation units: the edited sources, and every source that includes an edited header, directly or through other
# headers (by file name, so it may build a few more than needed, never fewer).
tus=()
declare -A seen=()
frontier=()
for f in "${edited[@]}"; do
    if [[ ${f} =~ ${SRC_RE} ]]; then
        tus+=("${REPO}/${f}")
        continue
    fi
    name=$(basename "${f}")
    [[ -n ${seen[${name}]:-} ]] || { seen[${name}]=1; frontier+=("${name}"); }
done
# Each round finds the files including a header of the last round; the headers among them make the next round.
while [[ ${#frontier[@]} -gt 0 ]]; do
    names=$(printf '%s\n' "${frontier[@]}" | sed 's/[][\.*^$+?(){}|/]/\\&/g' | paste -sd'|')
    frontier=()
    while read -r f; do
        [[ -n ${f} ]] || continue
        if [[ ${f} =~ ${SRC_RE} ]]; then
            tus+=("${REPO}/${f}")
            continue
        fi
        name=$(basename "${f}")
        [[ -n ${seen[${name}]:-} ]] || { seen[${name}]=1; frontier+=("${name}"); }
    done < <(git grep --untracked -lE "#[[:space:]]*include[[:space:]]*[<\"]([^>\"]*/)?(${names})[>\"]" \
        -- lib apps tests include | grep -E "${CPP_RE}" || true)
done

# Each object's CMake target is in its output path: <dir>/CMakeFiles/<target>.dir/<source>.o.
mapfile -t objects < <(printf '%s\n' "${tus[@]}" | sort -u | as_json |
    jq -r --slurpfile db "${db}" '. as $tus | $db[0][] | select(.file as $f | $tus | index($f)) | .output // empty' |
    sort -u)
mapfile -t targets < <(printf '%s\n' "${objects[@]}" | sed -nE 's#(.*/)?CMakeFiles/([^/]+)\.dir/.*#\2#p' | sort -u)
mapfile -t test_targets < <(printf '%s\n' "${objects[@]}" | grep '^tests/' |
    sed -nE 's#.*/CMakeFiles/([^/]+)\.dir/.*#\1#p' | sort -u || true)

# Test executables that link an edited target, directly or through other libraries, cover the edit too. CMake's
# dependers graphs list them; the test executables are the targets with objects under tests/.
graph="${out}/graph/deps.dot"
mkdir -p "${out}/graph"
if [[ ${#targets[@]} -gt 0 ]] && cmake --graphviz="${graph}" "${BUILD}" > "${out}/graph.log" 2>&1; then
    mapfile -t test_targets < <({
        printf '%s\n' "${test_targets[@]}"
        for t in "${targets[@]}"; do
            [[ ! -f ${graph}.${t}.dependers ]] || sed -nE 's/.*label = "([^"]+)".*/\1/p' "${graph}.${t}.dependers"
        done | sort -u | comm -12 - <(jq -r '.[].output // empty' "${db}" | grep '^tests/' |
            sed -nE 's#.*/CMakeFiles/([^/]+)\.dir/.*#\1#p' | sort -u)
    } | sed '/^$/d' | sort -u)
    mapfile -t targets < <(printf '%s\n' "${targets[@]}" "${test_targets[@]}" | sed '/^$/d' | sort -u)
elif [[ ${#targets[@]} -gt 0 ]]; then
    printf 'warning: cmake --graphviz failed, see validation/graph.log; tests that only link an edited library are not run\n' >&2
fi

details=(
    "Edited files: ${#edited[@]}; reformatted: ${#formatted[@]}${formatted[*]:+ (${formatted[*]})}"
    "Targets built: ${#targets[@]}; test executables: ${#test_targets[@]}${test_targets[*]:+ (${test_targets[*]})}"
)

if [[ ${#targets[@]} -eq 0 ]]; then
    finish "failed: no target in compile_commands.json builds the edited files" "${details[@]}"
    exit 1
fi
if ! cmake --build "${BUILD}" --parallel --target "${targets[@]}" > "${out}/build.log" 2>&1; then
    tail -n 40 "${out}/build.log" >&2
    finish "failed: build, see validation/build.log" "${details[@]}"
    exit 1
fi

# --- test ------------------------------------------------------------------------------------------------------------

if [[ ${#test_targets[@]} -eq 0 ]]; then
    finish "ok: built ${#targets[@]} targets; no test executable covers an edited file" "${details[@]}"
    exit
fi

# Tests are matched by the executable they run, so gtest-discovered tests (one per case) are all picked up. Discovery
# happens at build time, hence after the build.
mapfile -t tests < <(ctest --test-dir "${BUILD}" --show-only=json-v1 |
    jq -r --argjson ts "$(printf '%s\n' "${test_targets[@]}" | as_json)" \
        '.tests[] | select((.command[0] // "") | split("/") | last | IN($ts[])) | .name')
if [[ ${#tests[@]} -eq 0 ]]; then
    finish "ok: built ${#targets[@]} targets; the test executables register no ctest test" "${details[@]}"
    exit
fi

regex="^($(printf '%s\n' "${tests[@]}" | sed 's/[][\.*^$+?(){}|/]/\\&/g' | paste -sd'|'))\$"
if ctest --test-dir "${BUILD}" -R "${regex}" --output-on-failure > "${out}/test.log" 2>&1; then
    finish "ok: built ${#targets[@]} targets; $(grep -E 'tests passed' "${out}/test.log" | tail -n 1)" "${details[@]}"
else
    grep -A 1000 'The following tests FAILED' "${out}/test.log" >&2 || tail -n 40 "${out}/test.log" >&2
    finish "failed: tests, see validation/test.log; $(grep -E 'tests passed' "${out}/test.log" | tail -n 1)" \
        "${details[@]}"
    exit 1
fi
