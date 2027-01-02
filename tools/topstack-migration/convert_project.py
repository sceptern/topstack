#!/usr/bin/env python3
"""V106: converts a project of several files and keeps what works.

  convert_project.py ROOT --out COPY --build "make CXXFLAGS=-std=c++20" --test "./tests" [--flags="-std=c++20 -Isrc"] [FILE...]

ROOT is never changed. The project is copied, built and tested as it is, each FILE is converted by itself (all files of compile_commands.json when none is named), and the
copy is built and tested again. When that fails, the files go in one at a time and only those stay with which it still builds, passes and prints the same. --goose also asks
the verifier about each file that stayed. The build finds TopStack by itself (CPLUS_INCLUDE_PATH); it has to use C++20."""
import argparse, json, os, re, shlex, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent; REPO = HERE.parents[1]
OLD = re.compile(r"\bnew\s+[\w:(]|\bdelete\b(?!\s*;)|\bstd::(?:vector|string|list|deque|stack|queue|map|set|unordered_map|unordered_set)\b|\bmalloc\s*\(|\bfree\s*\(")
NEW = re.compile(r"\btopstack::(?:heap_new|heap_delete|GrowBuf|Str|Scope|make)\w*")


def count(rx, text): return len(rx.findall(re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', "", text, flags=re.S)))


class Project:
    def __init__(self, a):
        self.a, self.out = a, Path(a.out).resolve()
        inc = str(REPO / "include"); old = os.environ.get("CPLUS_INCLUDE_PATH"); self.env = dict(os.environ, CPLUS_INCLUDE_PATH=inc + (os.pathsep + old if old else ""))

    def run(self, cmd):
        try: p = subprocess.run(cmd, shell=True, cwd=self.out, env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=self.a.timeout)
        except subprocess.TimeoutExpired: return 124, b"took too long"
        return p.returncode, p.stdout

    def works(self):
        """(nothing wrong, or what is)"""
        if self.a.clean: self.run(self.a.clean)
        rc, text = self.run(self.a.build)
        if rc: return "does not build: " + next((l for l in text.decode(errors="replace").split("\n") if "error" in l or "undefined" in l), text.decode(errors="replace")[-200:])[:300]
        rc, text = self.run(self.a.test); text = re.sub(self.a.ignore.encode(), b"", text) if self.a.ignore else text
        if not hasattr(self, "want"): self.want = (rc, text); return "" if rc == 0 else f"the tests fail as it is (exit status {rc})"
        if rc != self.want[0]: return f"the tests fail (exit status {rc}): " + text.decode(errors="replace").strip()[-200:]
        return "" if text == self.want[1] else "the tests print something else"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root"); p.add_argument("files", nargs="*"); p.add_argument("--out", required=True); p.add_argument("--build", required=True); p.add_argument("--test", required=True)
    p.add_argument("--clean", default=""); p.add_argument("--flags", default="-std=c++20"); p.add_argument("--ignore", default="", help="what differs in the tests' output from run to run (a regular expression)")
    p.add_argument("--goose"); p.add_argument("--jobs", type=int, default=2); p.add_argument("--timeout", type=int, default=900); p.add_argument("--json")
    a = p.parse_args(); root = Path(a.root).resolve(); out = Path(a.out).resolve()
    if out.exists(): sys.exit(f"{out} is there already")
    flags = {}
    if a.files: flags = {f: shlex.split(a.flags) for f in a.files}
    elif (root / "compile_commands.json").exists():
        for e in json.loads((root / "compile_commands.json").read_text()):
            f = (Path(e["directory"]) / e["file"]).resolve(); w = e.get("arguments") or shlex.split(e["command"]); keep = []; i = 1
            while i < len(w):
                if w[i] in ("-I", "-isystem", "-D", "-include"): keep += w[i:i + 2]; i += 2; continue
                if re.match(r"-(?:I|D|isystem|U)", w[i]): keep.append(w[i])
                i += 1
            if f.is_relative_to(root): flags[str(f.relative_to(root))] = keep + ["-std=c++20"]
    else: sys.exit("name the files to convert, or make compile_commands.json")
    shutil.copytree(root, out, ignore=shutil.ignore_patterns(".git"), symlinks=True); pr = Project(a)
    if (w := pr.works()): sys.exit("the project itself: " + w)
    tool = [sys.executable, str(HERE / "topstack_heap_convert.py")]; scopes = REPO / "tools/topstack-scopes/build/topstack-scopes"; made = {}

    def convert(f):
        src = (out / f).read_text(errors="surrogateescape")
        t = (out / f).parent / f"topstack_tmp_{Path(f).name}"                                    # beside it, so that its includes are found
        fl = [re.sub(r"^(-I|-isystem)(?!/)(.+)", lambda m: m[1] + str(out / m[2]), x) for x in flags[f]] + [f"-I{REPO / 'include'}"]
        q = subprocess.run([*tool, str(out / f), "-o", str(t), "--hoist-print-args", "--auto-certify", *(["--scopes", str(scopes)] if scopes.exists() else []), "--include", str(REPO / "include"), "--", *fl],
                           capture_output=True, text=True, errors="replace", cwd=out)
        new = t.read_text(errors="surrogateescape") if t.exists() else None
        if t.exists(): t.unlink()
        (out / "topstack_logs").mkdir(exist_ok=True); (out / "topstack_logs" / (f.replace("/", "_") + ".log")).write_text(q.stdout + q.stderr, errors="replace")
        return f, src, new, "" if q.returncode == 0 and new is not None else (q.stderr.strip().split("\n")[-1] or "the converter failed")[:200]
    with ThreadPoolExecutor(a.jobs) as ex:
        for f, src, new, why in ex.map(convert, flags): made[f] = [src, new, why]
    put = lambda f, t: (out / f).write_text(t, errors="surrogateescape")
    todo = [f for f, (s, n, w) in made.items() if not w and n != s]
    for f in todo: put(f, made[f][1])
    whole = pr.works() if todo else ""; kept = list(todo)
    if whole:
        for f in todo: put(f, made[f][0])
        kept = []
        for f in todo:
            put(f, made[f][1])
            if (w := pr.works()): put(f, made[f][0]); made[f][2] = w
            else: kept.append(f)
        pr.works()
    rows = []; sums = Path(tempfile.mkdtemp())
    def ask(f):
        v = subprocess.run([sys.executable, str(REPO / "verifier/certify.py"), str(out / f), "--json", "--goose", a.goose, "--summaries", str(sums), "--summary-out", str(sums / (f.replace("/", "_") + ".json")), "--",
                            *[re.sub(r"^(-I|-isystem)(?!/)(.+)", lambda m: m[1] + str(out / m[2]), x) for x in flags[f] if not x.startswith("-std")], "-std=c++20", "-fwrapv", "-fstack-clash-protection", "-ffp-contract=off", "-frounding-math", f"-I{REPO / 'include'}"],
                           capture_output=True, text=True, cwd=out, env=dict(os.environ, TOPSTACK_SUGGEST_SECONDS="0"))
        try: return json.loads(v.stdout)
        except ValueError: return {"result": "no answer", "problems": [(v.stdout + v.stderr).strip()[-200:]]}
    said = {}
    if a.goose:                                     # a caller is certified with what its callees' files left behind: as long as that gets further
        todo = list(kept)
        while todo:
            with ThreadPoolExecutor(a.jobs) as ex: now = dict(zip(todo, ex.map(ask, todo)))
            said.update(now); new = [f for f in todo if now[f]["result"] == "CERTIFIED"]
            todo = [f for f in todo if f not in new and any("but not certified here" in x for x in now[f]["problems"])] if new else []
    for f, (s, n, w) in made.items():
        r = {"file": f, "lines": s.count("\n"), "state": "kept" if f in kept else "unchanged" if not w else "left as it was", "why": w, "before": count(OLD, s), "after": count(OLD, n if f in kept else s), "topstack": count(NEW, n) if f in kept else 0}
        if f in said: r["verifier"] = said[f]["result"]; r["proved"], r["functions"] = (lambda x: (len(x.get("proved") or ()), len(x.get("proved") or ()) + len(x.get("open") or ())))(said[f].get("functions") or {}); r["refused"] = [" ".join(x.split())[:300] for x in said[f]["problems"][:12]]
        rows.append(r)
    for r in rows: print(f"{r['state']:15} {r['file']:40} {r['lines']:5} lines, old allocations and containers {r['before']} -> {r['after']}, TopStack {r['topstack']}" + (f"\n{'':16}{r['why']}" if r["why"] else "") + (f"\n{'':16}{r['verifier']}: {(r.get('refused') or [''])[0][:200]}" if "verifier" in r else ""))
    print(f"all together: {'works' if not whole else whole}\n{len(kept)} of {len(rows)} files converted and kept; the project builds and its tests pass" + (f"; {sum(r.get('verifier') == 'CERTIFIED' for r in rows)} certified, {sum(r.get('proved', 0) for r in rows)} of {sum(r.get('functions', 0) for r in rows)} functions proved" if a.goose else ""))
    if a.json: Path(a.json).write_text(json.dumps({"together": whole, "files": rows}, indent=1))


if __name__ == "__main__": main()
