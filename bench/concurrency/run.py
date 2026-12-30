# Runs the concurrency benchmarks built by run.sh and writes the tables. Start it through run.sh.
import json, os, platform, re, statistics, subprocess, sys, time

QUICK = os.environ.get("QUICK") == "1"
REPEAT = int(os.environ.get("REPEAT", "1" if QUICK else "3"))
cores = os.cpu_count() or 1
def default_threads():
    t, out = 1, []
    while t < cores: out.append(t); t *= 2
    out.append(cores)
    return out
THREADS = [int(x) for x in os.environ["THREADS"].split()] if os.environ.get("THREADS") else default_threads()
ONLY = os.environ.get("ONLY", "").split()
B = "build"

mallocs = [("glibc", "")]
for name, var in (("mimalloc", "MI"), ("jemalloc", "JE"), ("tcmalloc", "TC")):
    if os.environ.get(var): mallocs.append((name, os.environ[var]))
    else: print(f"{name} not found: skipped (set {var}=/path/to/lib.so to add it)")

def malloc_rows(prog):
    return [(f"malloc: {m}", f"{B}/{prog}_sys", lib) for m, lib in mallocs]

# Each benchmark: (name, rows, thread counts, args(threads), what the table shows)
#   a row is (label, binary, LD_PRELOAD library)
BANK_ROWS = [("std::mutex per account", f"{B}/bank_locks", ""),
             ("std::atomic per account, the two sides not together", f"{B}/bank_atomic", ""),
             ("TopStack update_all", f"{B}/bank_topstack", "")]
LARSON_S = "1" if QUICK else os.environ.get("LARSON_SECONDS", "3")
benches = [
    ("larson", malloc_rows("larson") + [("TopStack SlotPool, pools handed on with the slice", f"{B}/larson_slot", "")],
     THREADS, lambda t: [str(t), LARSON_S, "1"], "mops_per_s"),
    ("larson-kept", malloc_rows("larson") + [("TopStack SlotPool, pools handed on with the slice", f"{B}/larson_slot", "")],
     [max(THREADS)], lambda t: [str(t), LARSON_S, "0"], "mops_per_s"),
    ("xmalloc", malloc_rows("xmalloc") + [("TopStack SlotPool, objects sent back to their maker", f"{B}/xmalloc_slot", "")],
     sorted({max(1, t // 2) for t in THREADS}), lambda p: [str(p), "1" if QUICK else "10"], "mops_per_s"),
    ("threadtest", malloc_rows("threadtest") + [("TopStack Scope + make", f"{B}/threadtest_scope", "")],
     THREADS, lambda t: [str(t), "100" if QUICK else "1000"], "ms"),
    ("cache-scratch", malloc_rows("cache_scratch") + [("TopStack Scope + make", f"{B}/cache_scratch_scope", "")],
     THREADS, lambda t: [str(t), "1000", "50000" if QUICK else "500000"], "ms"),
    ("cache-thrash", malloc_rows("cache_thrash") + [("TopStack HeapPool", f"{B}/cache_thrash_heap", "")],
     THREADS, lambda t: [str(t), "1000", "50000" if QUICK else "500000"], "ms"),
    ("binary-trees", malloc_rows("binarytrees") + [("std::pmr arena per tree", f"{B}/binarytrees_pmr", ""),
        ("TopStack Scope + make, parallel_sum", f"{B}/binarytrees_scopepar", "")],
     THREADS, lambda t: [str(t), "16" if QUICK else os.environ.get("BT_DEPTH", "21")], "ms"),
    ("mpmc", [("std::mutex + condition variables", f"{B}/mpmc_mutex", ""), ("TopStack Queue", f"{B}/mpmc_topstack", "")],
     sorted({max(1, t // 2) for t in THREADS}), lambda p: [str(p), "1" if QUICK else "4"], "ms"),   # the mutex queue can take a minute for 2 million on 16 cores
    ("bank", BANK_ROWS, THREADS, lambda t: [str(t), "2" if QUICK else "16", "0"], "ms"),
    ("bank-popular", BANK_ROWS, THREADS, lambda t: [str(t), "2" if QUICK else "16", "50"], "ms"),
]
if ONLY: benches = [b for b in benches if b[0] in ONLY or (b[0] == "larson-kept" and "larson" in ONLY) or (b[0] == "bank-popular" and "bank" in ONLY)]

def run(binary, lib, args):
    env = dict(os.environ)
    env.pop("LD_PRELOAD", None)
    if lib: env["LD_PRELOAD"] = lib
    p = subprocess.run([binary] + args, env=env, capture_output=True, text=True, timeout=1800)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
    if p.returncode != 0 or not line:
        return {"error": f"exit {p.returncode}: {(p.stderr or p.stdout).strip()[-300:]}"}
    return dict(kv.split("=", 1) for kv in line.split()[1:])

stamp = time.strftime("%Y%m%d-%H%M%S")
raw = open(f"results/raw-{stamp}.jsonl", "w")
def sh(cmd):
    try: return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()
    except Exception: return ""
cpu = sh("lscpu | sed -n 's/^Model name: *//p'") or platform.processor()
info = {"cpu": cpu, "cores": cores, "kernel": platform.release(), "compiler": sh(os.environ.get("CXX", "g++") + " --version | head -1"),
        "mallocs": {m: os.path.basename(os.path.realpath(l)) for m, l in mallocs if l}, "threads": THREADS, "repeat": REPEAT, "quick": QUICK}
raw.write(json.dumps({"machine": info}) + "\n")
print(f"{cpu}, {cores} cores; threads {THREADS}; {REPEAT} pass(es){'; QUICK' if QUICK else ''}")
if QUICK: print("QUICK run: small sizes and one pass, to check that everything works. Start-up costs\n"
                "dominate at these sizes, so don't quote these numbers; run without QUICK=1 for those.")

summary, problems = [], []
t_start = time.time()
for name, rows, tlist, args, metric in benches:
    print(f"\n== {name}", flush=True)
    res = {}   # (label, t) -> list of results
    for rep in range(REPEAT):                     # passes interleaved, so drift hits every row alike
        for t in tlist:
            for label, binary, lib in rows:
                r = run(binary, lib, args(t))
                r.update({"label": label, "t": t, "pass": rep})
                raw.write(json.dumps({**r, "bench": name}) + "\n"); raw.flush()
                res.setdefault((label, t), []).append(r)
                if "error" in r: print(f"  {label}, {t}: FAILED {r['error']}", flush=True)
    # every row of one thread count must compute the same thing
    for t in tlist:
        checks = {r.get("check") for label, _, _ in rows for r in res[(label, t)] if "error" not in r}
        if name.startswith("larson"): checks.discard("ok")
        if len(checks) > 1 or any("WRONG" in str(c) for c in checks):
            problems.append(f"{name}, {t} threads: results differ {checks}")
    # table
    higher = metric == "mops_per_s"
    unit = "million ops/s (higher is better)" if higher else "ms (lower is better)"
    tname = "producers" if name in ("xmalloc", "mpmc") else "threads"
    lines = [f"### {name}", "", f"Median of {REPEAT}, {unit}. Last column: peak memory at {max(tlist)} {tname}.", "",
             "| | " + " | ".join(f"{t} {tname[:-1] if t == 1 else tname}" for t in tlist) + " | MB |",
             "|---|" + "---:|" * (len(tlist) + 1)]
    for label, _, _ in rows:
        cells = []
        for t in tlist:
            ok = [float(r[metric]) for r in res[(label, t)] if "error" not in r]
            cells.append(("%.1f" % statistics.median(ok) if higher else "%.0f" % statistics.median(ok)) if ok else "failed")
        mb = [float(r["rss_mb"]) for r in res[(label, max(tlist))] if "error" not in r]
        lines.append(f"| {label} | " + " | ".join(cells) + f" | {max(mb):.0f} |" if mb else f"| {label} | " + " | ".join(cells) + " | |")
    block = "\n".join(lines)
    print(block, flush=True)
    summary.append(block)

mins = (time.time() - t_start) / 60
head = ["# TopStack concurrency benchmarks", "",
        f"- Machine: {cpu}, {cores} cores, Linux {info['kernel']}",
        f"- Compiler: {info['compiler']}; flags as bench/compare.sh (-O2 -DNDEBUG, huge pages off)",
        f"- Allocators: glibc" + "".join(f", {m} ({f})" for m, f in info["mallocs"].items()),
        f"- {REPEAT} pass(es), interleaved; took {mins:.0f} minutes" + (" (QUICK: small sizes, not for publishing)" if QUICK else ""), ""]
if problems: head += ["**Problems:**", ""] + [f"- {p}" for p in problems] + [""]
out = f"results/summary-{stamp}.md"
open(out, "w").write("\n".join(head) + "\n" + "\n\n".join(summary) + "\n")
print(f"\n{'PROBLEMS: ' + '; '.join(problems) if problems else 'all checks match'}")
print(f"wrote {out} and results/raw-{stamp}.jsonl ({mins:.0f} minutes)")
sys.exit(1 if problems else 0)
