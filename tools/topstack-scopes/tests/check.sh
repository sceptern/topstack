#!/bin/bash
# Checks topstack-scopes on test files that mark their own answers: a line with
# "// YES" (a function) or "// YES-LOOP" (a loop body) is where a Scope should be
# suggested, and it should be suggested nowhere else. Then --fix: each fixed program
# must build, print the same, use no more of the plain stack, and get no more
# suggestions.
#
#   tools/topstack-scopes/tests/check.sh [path/to/topstack-scopes]
#
# CXX picks the compiler for the test programs (default c++).
set -u
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
tool=$(realpath "${1:-$here/../build/topstack-scopes}")
cxx=${CXX:-c++}
flags="-std=c++20 -I $root/include"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
[ -x "$tool" ] || { echo "no tool at $tool (build it, or name it)"; exit 1; }
fails=0
ok()   { echo "ok   $1"; }
bad()  { echo "FAIL $1"; fails=$((fails + 1)); }

# file:line of each marker, and of each warning
expected() { for f in "$@"; do grep -nE '// YES(-LOOP)?([^A-Za-z]|$)' "$f" | cut -d: -f1 | sed "s|^|$(basename "$f"):|"; done | sort; }
got()      { sed -nE 's|^(.*/)?([^/:]+):([0-9]+): warning:.*|\2:\3|p' | sort; }

# Same results, and no more of the plain stack in use at the end.
same_run() {   # same_run <name> <original binary> <fixed binary>
    local a b
    a=$("$2") || { bad "$1: the original program failed"; return; }
    b=$("$3") || { bad "$1: the fixed program failed"; return; }
    if [ "$(grep -v 'plain stack in use' <<<"$a")" != "$(grep -v 'plain stack in use' <<<"$b")" ]; then
        bad "$1: the fixed program prints something else"; diff <(echo "$a") <(echo "$b"); return
    fi
    local ua ub
    ua=$(grep 'plain stack in use' <<<"$a" | grep -oE '[0-9]+' | tail -1)
    ub=$(grep 'plain stack in use' <<<"$b" | grep -oE '[0-9]+' | tail -1)
    if [ -n "$ua" ] && [ "$ub" -gt "$ua" ]; then bad "$1: the fixed program uses more ($ub > $ua bytes)"; return; fi
    ok "$1: --fix builds and prints the same${ua:+ (plain stack at the end: $ua -> $ub bytes)}"
}

# One file on its own.
one() {   # one <file> [files to link with it]
    local f=$1; shift
    local out
    out=$("$tool" "$here/$f" -- $flags 2>"$tmp/err")
    if [ -s "$tmp/err" ]; then bad "$f: the tool printed errors"; cat "$tmp/err"; return; fi
    if diff <(expected "$here/$f") <(got <<<"$out") >"$tmp/d"; then
        ok "$f: $(got <<<"$out" | wc -l) suggested, as marked"
    else
        bad "$f: (< marked but not found, > found but not marked)"; cat "$tmp/d"
    fi
    grep -q 'int main' "$here/$f" || return 0
    # --fix on a copy
    local d=$tmp/${f%.cpp}
    mkdir -p "$d"
    cp "$here/$f" "$d/"
    "$tool" --fix "$d/$f" -- $flags >/dev/null 2>&1
    local extra=()
    for e in "$@"; do extra+=("$here/$e"); done
    $cxx $flags -O1 "$here/$f" "${extra[@]}" -o "$d/orig" || { bad "$f: doesn't build"; return; }
    $cxx $flags -O1 "$d/$f" "${extra[@]}" -o "$d/fixed" || { bad "$f: the fixed file doesn't build"; return; }
    same_run "$f" "$d/orig" "$d/fixed"
    local again
    again=$("$tool" "$d/$f" -- $flags 2>/dev/null | grep -c warning)
    [ "$again" = 0 ] && ok "$f: nothing more to suggest after --fix" || bad "$f: $again more suggestions after --fix"
}

one cases.cpp cases_extern.cpp
one lambdas.cpp
one loops.cpp
one tmpl.cpp
one index.cpp
one vector.cpp
one heap.cpp

# A project of five files, through compile_commands.json.
p=$tmp/project
cp -r "$here/project" "$p"
cmake -S "$p" -B "$p/build" -DCMAKE_CXX_COMPILER="$cxx" -DTOPSTACK_INCLUDE="$root/include" >/dev/null &&
    cmake --build "$p/build" >/dev/null || { bad "project: doesn't build"; exit 1; }
out=$("$tool" -p "$p/build" --project 2>"$tmp/err")
if [ -s "$tmp/err" ]; then bad "project: the tool printed errors"; cat "$tmp/err"; fi
if diff <(expected "$here"/project/src/*) <(got <<<"$out") >"$tmp/d"; then
    ok "project: $(got <<<"$out" | wc -l) suggested across the files, as marked"
else
    bad "project: (< marked but not found, > found but not marked)"; cat "$tmp/d"
fi
low=$("$tool" -p "$p/build" --project --low-memory 2>/dev/null)
[ "$low" = "$out" ] && ok "project: --low-memory gives the same" || bad "project: --low-memory differs"
# use.cpp read alone sees only tmpl_work<false>; tree.cpp's tmpl_work<true> keeps its
# memory, so the template in tree.h must get no Scope.
alone=$("$tool" -p "$p/build" "$p/src/use.cpp" 2>/dev/null)
grep -q "'tmpl_work'" <<<"$alone" && bad "use.cpp alone: a Scope in a header template" ||
    ok "use.cpp alone: no Scope in tree.h's template (other files may use it differently)"
cp "$p/build/app" "$tmp/app_orig"
"$tool" -p "$p/build" --project --fix >/dev/null 2>&1
cmake --build "$p/build" >/dev/null || { bad "project: the fixed project doesn't build"; exit 1; }
same_run "project" "$tmp/app_orig" "$p/build/app"
again=$("$tool" -p "$p/build" --project 2>/dev/null | grep -c warning)
[ "$again" = 0 ] && ok "project: nothing more to suggest after --fix" || bad "project: $again more suggestions after --fix"

echo
[ $fails = 0 ] && echo "all passed" || echo "$fails failed"
exit $((fails > 0))
