#!/usr/bin/env bash
# Tests for topstack_heap_convert.py.
#   GOOSE=path/to/goose tests/check.sh        (without GOOSE, the verifier part is skipped)
# Needs libclang for Python, a C++20 compiler, and topstack-scopes built in
# tools/topstack-scopes/build (or TOPSTACK_SCOPES set).
# It runs itself JOBS times at once (default: one per core), each with its share of the cases.
set -u
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
tool="$here/../topstack_heap_convert.py"
scopes=${TOPSTACK_SCOPES:-$root/tools/topstack-scopes/build/topstack-scopes}
cxx=${CXX:-c++}
out=${KEEP_OUT:-$(mktemp -d)}; [ -z "${KEEP_OUT:-}" ] && trap 'rm -rf "$out"' EXIT; mkdir -p "$out"
flags=(-std=c++20 -Wno-register "-I$root/include")
if [ -z "${PART:-}" ] && [ "${JOBS:=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)}" -gt 1 ]; then
  pids=(); for ((k = 0; k < JOBS; k++)); do
    PART=$k JOBS=$JOBS KEEP_OUT="$out" bash "$0" > "$out/part$k.txt" 2>&1 < /dev/null & pids+=($!); done
  rc=0; for ((k = 0; k < JOBS; k++)); do wait "${pids[k]}" || rc=1; grep -v "^all passed" "$out/part$k.txt"; done
  [ $rc = 0 ] && echo "all passed"; exit $rc
fi
exec < /dev/null     # some of the programs read their input
part=${PART:-0} jobs=${JOBS:-1} count=0
mine() { count=$((count + 1)); [ $((count % jobs)) = "$part" ]; }     # this copy's share of the cases
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }

# 1. The swap alone: every clean program builds and prints what the original prints.
for f in "$here"/a*.cpp; do
  mine || continue
  b=$(basename "$f" .cpp)
  python3 "$tool" "$f" -o "$out/$b.cpp" -- "${flags[@]}" > "$out/$b.swap.log" 2>&1
  "$cxx" "${flags[@]}" "$f" "$here/driver.cpp" -o "$out/$b.orig" &&
  "$cxx" "${flags[@]}" "$out/$b.cpp" "$here/driver.cpp" -o "$out/$b.conv" || { bad "$b builds"; continue; }
  [ "$("$out/$b.orig")" = "$("$out/$b.conv")" ] && ok "$b: the swap prints the same" || bad "$b: the swap prints something else"
done

# 2. Cases the swap leaves alone, and deletes of what they made.
if mine; then
python3 "$tool" "$here/edge_skips.cpp" -o "$out/edge.cpp" -- "${flags[@]}" > "$out/edge.log" 2>&1
for want in "line 8: new T[n]" "line 9: delete[]" "line 11: placement new" "line 12: handed to a smart pointer" \
            "line 13: handed to reset()" "line 14: new auto" "line 15: frees memory from a new left as written" \
            "line 16: a new written by a macro" "line 17: frees memory from a new left as written"; do
  grep -qF "$want" "$out/edge.log" || bad "edge_skips: report lacks '$want'"
done
grep -qF "heap_new<N>(1, topstack::heap_new<N>(2, nullptr))" "$out/edge.cpp" || bad "edge_skips: nested new"
"$cxx" "${flags[@]}" "$here/edge_skips.cpp" -o "$out/edge.orig" && "$cxx" "${flags[@]}" "$out/edge.cpp" -o "$out/edge.conv" &&
  "$out/edge.orig" && "$out/edge.conv" && ok "edge_skips: skips, builds and gives the same result" || bad "edge_skips runs"
fi

# 3. The use-after-free check follows the code that can run after a delete: correct
#    programs get no report, and each function in buggy_flow.cpp gets one.
if mine; then
python3 "$tool" "$here/clean_flow.cpp" -o "$out/cf.cpp" -- "${flags[@]}" > "$out/cf.log" 2>&1
if grep -q "use after free\|double delete" "$out/cf.log"; then bad "clean_flow: false report"; sed 's/^/     /' "$out/cf.log"
else "$cxx" "${flags[@]}" "$here/clean_flow.cpp" -o "$out/cf.orig" && "$cxx" "${flags[@]}" "$out/cf.cpp" -o "$out/cf.conv" &&
  [ "$("$out/cf.orig")" = "$("$out/cf.conv")" ] && ok "clean_flow: no false reports, prints the same" || bad "clean_flow runs"; fi
python3 "$tool" "$here/buggy_flow.cpp" -o "$out/bf.cpp" -- "${flags[@]}" > "$out/bf.log" 2>&1
for f in d1 d2 d3 d4 d5; do
  grep -q "use after free in $f:" "$out/bf.log" && ok "buggy_flow: $f reported" || { bad "buggy_flow: $f missed"; cat "$out/bf.log"; }
done
fi

# 4. The whole run: Scopes, the verifier, and what each program's report must say.
if [ -z "${GOOSE:-}" ]; then echo "skip the verifier part: set GOOSE"; exit $fail; fi
while IFS='|' read -r b want; do
  b=$(echo "$b" | xargs); want=$(echo "$want" | sed 's/^ *//')
  case "$b" in ''|'#'*) continue;; esac
  mine || continue
  python3 "$tool" "$here/$b.cpp" -o "$out/$b.full.cpp" --hoist-print-args --scopes "$scopes" \
    --verify "$root/verifier/certify.py" --goose "$GOOSE" --include "$root/include" --drop-refused-deletes \
    -- "${flags[@]}" > "$out/$b.full.log" 2>&1
  rc=$?
  if grep -qF "$want" "$out/$b.full.log"; then
    case "$b" in a1*|a2*|a3*|a5*|a6*) [ $rc = 0 ] && ok "$b: certified" || bad "$b: rc $rc";;
                 *) [ $rc = 1 ] && ok "$b: $want" || bad "$b: rc $rc";; esac
  else bad "$b: report lacks '$want'"; sed 's/^/     /' "$out/$b.full.log"; fi
done < "$here/expected.txt"
# 5. --auto-certify: array, vector, std:: and list-idiom rewrites make whole programs certify and print the same.
original() {     # c22 and c36 are C, and not C++ at all
  if [ "$1" = c22_old_c ]; then "${CC:-cc}" -x c -std=gnu89 -w "$here/$1.cpp" -o "$out/$1.orig"
  elif [ "$1" = c36_modern_c ]; then "${CC:-cc}" -x c -std=gnu2x -w "$here/$1.cpp" -o "$out/$1.orig"
  else "$cxx" "${flags[@]}" "$here/$1.cpp" -o "$out/$1.orig"; fi
}
ran=" "
for b in c1_arrays c2_vectors c3_list_idioms c4_objects_and_queues c5_strings c6_maps c7_heap_arrays c8_array_classes c10_map_find c11_struct_arrays c12_tree c13_list_class c14_queue_class c16_std_string c17_strings_in_structs c19_small_forms c20_c_program c21_out_of_memory c22_old_c c23_c_forms c24_idioms c25_iterators c26_lists c27_maps_sets c28_vector_results c29_c_stack c30_pointer_tables c34_arena c35_lookups c36_modern_c c37_links c38_trie c39_hash_map c40_c_strings c41_c_heap c42_realloc c43_objects c44_sorts c45_text_numbers c46_smart_nodes c47_small_links c49_string_ops c50_read_strings c51_heads c53_read_chars c56_growing_c_stack c57_matrix_in_struct c58_counted c59_default_text c60_accessors c61_parser c62_hash_table c63_ast_arena c64_pmr_list c65_events c66_queens c67_erases c68_primes c69_recursive_results c71_shared_pointers c72_shared_c_pointers c73_two_pointers c74_phrases c75_global_texts c76_struct_tables c77_read_texts c78_class_templates c79_more_phrases c80_string_groups c81_padded_letters c83_default_copies c84_copied_line c85_whole_floats c86_container_uses c87_long_names c88_named_parts c90_matrices c91_bits_as_bool c93_gcd c94_more_uses c99_read_only_and_widths c100_objects_of_the_file c101_small_spellings c104_untested_in_a_test c107_matrix_class c108_polynomial_class c109_builder c110_virtual_texts c111_inventory c112_read_numbers c113_optional_tuple c114_tuples c115_nested_structs c116_fixed_streams c117_bits_and_tables c118_matrix_uses c119_cases_with_vectors c120_common_uses c121_text_uses c122_list_class c123_more_uses c124_stack_of_vector c125_rows_and_shows c126_templates_of_themselves c135_lifted_lambdas c137_rows_loops c138_text_streams c139_number_texts c140_padded_searches c141_lists_erases c142_const_enums c143_enum_objects c144_elements c145_small_v104 c146_cached c147_class_template c151_global_texts c153_long_comparisons c156_text_scopes c190_main_status c191_static_constants c193_bit_calls c194_paren_texts c196_static_pairs c197_bool_numbers c199_returned_choices c200_last_spellings c201_emplaced c202_second_round c203_plain_decls c205_count_constant; do
  mine || continue; ran="$ran $b"
  python3 "$tool" "$here/$b.cpp" -o "$out/$b.auto.cpp" --hoist-print-args --auto-certify \
    --verify "$root/verifier/certify.py" --goose "$GOOSE" --include "$root/include" --drop-refused-deletes \
    -- "${flags[@]}" > "$out/$b.auto.log" 2>&1
  rc=$?
  if [ $rc = 0 ] && grep -q "verifier: topstack_main line .*: CERTIFIED" "$out/$b.auto.log" &&
     original "$b" && "$cxx" "${flags[@]}" "$out/$b.auto.cpp" -o "$out/$b.auto" &&
     [ "$("$out/$b.orig")" = "$("$out/$b.auto")" ]; then ok "$b: certified, prints the same"
  else bad "$b: rc $rc"; sed 's/^/     /' "$out/$b.auto.log"; fi
done
[ "${ran/c47_/}" = "$ran" ] || { grep -q "topstack::OptRef16<T>" "$out/c47_small_links.auto.cpp" && ok "c47_small_links: links of 2 bytes" || bad "c47_small_links: no OptRef16"; }
# 5a. c21 with less and less memory: each run prints the right answer or stops with std::abort() and prints nothing, and in one of them
# it is the buffer that got no memory (no message; the thread's own stack has one). The limit is on memory that can be written, so it does
# not depend on how much address space the stacks reserve. Where the system has no such limit, or a sanitizer needs more, nothing to test.
c21_limits() {
  local mb rc buffer=0 stops=0 want got
  want=$("$out/c21_out_of_memory.auto") || return 0
  for mb in $(seq 2 48); do
    got=$( (ulimit -c 0; ulimit -d $((mb * 1024)) && exec "$out/c21_out_of_memory.auto") 2> "$out/c21.err"); rc=$?
    if [ $rc = 134 ] && [ -z "$got" ]; then stops=1; grep -q "topstack:" "$out/c21.err" || buffer=1
    elif [ $rc != 0 ] || [ "$got" != "$want" ]; then bad "c21_out_of_memory: with $mb MB rc $rc, printed: $got"; return; fi
  done
  [ $stops = 0 ] && return
  [ $buffer = 1 ] && ok "c21_out_of_memory: stops" || bad "c21_out_of_memory: no limit made the buffer fail"
}
[ "${ran/c21_/}" != "$ran" ] && c21_limits 2> /dev/null
# 5b. (V104) c156 makes texts all the time; without a Scope for them it needs over 1000 MB
[ "${ran/c156_/}" = "$ran" ] || { (ulimit -d 200000; "$out/c156_text_scopes.auto" > /dev/null 2>&1) && ok "c156_text_scopes: with 200 MB" || bad "c156_text_scopes: needs more than 200 MB"; }
# 5b. Rewrites that once changed the output, in programs that need not certify.
for b in c15_same_output c206_const_picks c207_string_kinds c208_gcc_header c18_lambda_return c31_same_again c33_rows c48_array_in_struct c52_fill_table c54_input_state c70_moved_cursor c82_container_groups c89_same_order c92_constructor_works c95_copies_stay_apart c96_widths_and_order c97_shared_by_constructor c98_width_and_struct_text c102_objects_that_stay c103_read_on_some_runs c105_reads_beside_a_change c106_kept_over_a_change c127_objects_that_stay c128_nested_values c129_uses_that_stay c130_texts_bits_bases c131_class_families c132_vector_frees c133_whole_texts c134_stretches c136_rows_any c148_read_all c149_handed_functions c150_global_tables c152_iterator_params c154_text_rows c155_changed_meanwhile c157_texts_that_stay c192_static_constants_stay c195_folds c204_hash_order c198_whole_args c158_smart_owner c159_places_of_tables c160_recursive_vectors c161_letter_tables c162_value_arrays c163_digits c164_hex_streams c165_last_forms c166_changed_numbers c167_bases_and_dice c168_unique_tests c169_functions_and_defaults c170_shared_struct c171_forward_classes c172_recursive_more; do
  mine || continue
python3 "$tool" "$here/$b.cpp" -o "$out/$b.auto.cpp" --hoist-print-args --auto-certify \
  --verify "$root/verifier/certify.py" --goose "$GOOSE" --include "$root/include" --drop-refused-deletes \
  -- "${flags[@]}" > "$out/$b.auto.log" 2>&1
if "$cxx" "${flags[@]}" "$here/$b.cpp" -o "$out/$b.orig" && "$cxx" "${flags[@]}" "$out/$b.auto.cpp" -o "$out/$b.auto" &&
   [ "$("$out/$b.orig")" = "$("$out/$b.auto")" ]; then ok "$b: prints the same"; else bad "$b: prints something else"; fi
done
# 6. A program that writes past its array: nothing is added to it, it is not certified, and the
#    report names the line of the bad write and the test to write there.
if mine; then
b=c9_out_of_range
python3 "$tool" "$here/$b.cpp" -o "$out/$b.auto.cpp" --hoist-print-args --auto-certify \
  --verify "$root/verifier/certify.py" --goose "$GOOSE" --include "$root/include" -- "${flags[@]}" > "$out/$b.auto.log" 2>&1
rc=$?
at=$(grep -n "a\[i\] = i;" "$out/$b.auto.cpp" | cut -d: -f1)
if [ $rc = 1 ] && grep -q "line $at in topstack_main: not proved: cannot show that .i. is below .a.size().*if (i >= 0 && i < a.size())" "$out/$b.auto.log" &&
   ! grep -q "check_index\|a.size()" "$out/$b.auto.cpp"; then ok "$b: not certified, line $at reported, no check added"
else bad "$b: rc $rc"; sed 's/^/     /' "$out/$b.auto.log"; fi
fi
# 7. The same for a vector of pointers, and what main returns stays (V75).
if mine; then
b=c32_pointer_out_of_range
python3 "$tool" "$here/$b.cpp" -o "$out/$b.auto.cpp" --hoist-print-args --auto-certify \
  --verify "$root/verifier/certify.py" --goose "$GOOSE" --include "$root/include" --drop-refused-deletes -- "${flags[@]}" > "$out/$b.auto.log" 2>&1
rc=$?
at=$(grep -n "= a\[k\].p;" "$out/$b.auto.cpp" | cut -d: -f1)
if [ $rc = 1 ] && grep -q "line $at in topstack_main: not proved: cannot show that .k. is between 0 and .a.size(). - 1" "$out/$b.auto.log" &&
   ! grep -q "a.size()" "$out/$b.auto.cpp" && "$cxx" "${flags[@]}" "$out/$b.auto.cpp" -o "$out/$b.auto" &&
   [ "$(echo 2 | "$out/$b.auto")" = 2 ] && { echo x | "$out/$b.auto" > /dev/null; [ $? = 1 ]; }; then ok "$b: not certified, line $at reported, no check added"
else bad "$b: rc $rc"; sed 's/^/     /' "$out/$b.auto.log"; fi
fi
# 8. OpenMP loops (V85): these run on every core, those stay on one thread, and it prints the same with any number of threads.
if mine; then
b=c55_parallel_loops
python3 "$tool" "$here/$b.cpp" -o "$out/$b.auto.cpp" --hoist-print-args --auto-certify \
  --verify "$root/verifier/certify.py" --goose "$GOOSE" --include "$root/include" --drop-refused-deletes -- "${flags[@]}" > "$out/$b.auto.log" 2>&1
rc=$?
if [ $rc = 0 ] && "$cxx" "${flags[@]}" "$here/$b.cpp" -o "$out/$b.orig" && "$cxx" "${flags[@]}" -pthread "$out/$b.auto.cpp" -o "$out/$b.auto" &&
   [ "$("$out/$b.orig")" = "$(TOPSTACK_THREADS=1 "$out/$b.auto")" ] && [ "$("$out/$b.orig")" = "$(TOPSTACK_THREADS=4 "$out/$b.auto")" ]; then ok "$b: certified, prints the same"
else bad "$b: rc $rc"; sed 's/^/     /' "$out/$b.auto.log"; fi
for n in 29 37 70; do grep -q "OpenMP loop at line $n: runs on every core" "$out/$b.auto.log" && ok "$b: line $n is parallel" || bad "$b: line $n is not parallel"; done
for want in "line 44: stays on one thread: it reads .marks\[i - 1\]., an element another step writes: a race" "line 50: stays on one thread: two steps could write the same element" \
            "line 80: stays on one thread: a reduction with .max. has no equal"; do
  grep -q "OpenMP loop at $want" "$out/$b.auto.log" && ok "$b: ${want%%:*} stays" || bad "$b: report lacks '$want'"
done
grep -q "topstack_loop [0-9]" "$out/$b.auto.cpp" && bad "$b: a mark stayed behind"
fi
# 9. (V105) Files of a project, each converted by itself: they still link and print the same, what other files call keeps its name and types, and only
# objects that the file makes and deletes itself come from HeapPool.
if mine; then
p="$out/project"; mkdir -p "$p"; cp "$here"/project/* "$p/"; rc=0
for b in geo main other; do
  python3 "$tool" "$p/$b.cpp" -o "$p/$b.out.cpp" --hoist-print-args --auto-certify ${scopes:+$([ -x "$scopes" ] && echo --scopes "$scopes")} --include "$root/include" -- "${flags[@]}" > "$p/$b.log" 2>&1 || rc=1
done
if [ $rc = 0 ] && "$cxx" "${flags[@]}" "$p"/{geo,main,other}.cpp -o "$p/orig" && "$cxx" "${flags[@]}" "$p"/{geo,main,other}.out.cpp -o "$p/auto" && [ "$("$p/orig")" = "$("$p/auto")" ]; then ok "project: links and prints the same"
else bad "project: rc $rc"; fi
grep -q "heap_new<Impl>" "$p/geo.out.cpp" && ! grep -q "heap_new<\(Square\|Log\|geo::Log\|Cell\)" "$p"/*.out.cpp && ok "project: what goes to other files keeps new and delete" || bad "project: the wrong objects come from HeapPool"
grep -q " failed (" "$p"/*.log && bad "project: $(grep -ho "[a-z_]* failed ([A-Za-z]*)" "$p"/*.log | head -1)" || ok "project: no rule failed"
python3 "$here/../convert_project.py" "$here/project" --out "$out/whole" --build "$cxx -std=c++20 geo.cpp main.cpp other.cpp -o t" --test ./t --flags=-std=c++20 geo.cpp main.cpp other.cpp > "$out/whole.log" 2>&1 && grep -q "3 of 3 files converted and kept" "$out/whole.log" && ok "project: converted as a whole" || bad "project: convert_project.py: $(tail -1 "$out/whole.log")"
fi
[ $fail = 0 ] && echo "all passed"
exit $fail
