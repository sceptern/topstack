"""V104: a std::vector<std::vector<T>> of any use, after flat_matrices, link_rows and row_vectors have left it: rows of different lengths that grow, shrink, are sorted, swapped or handed on.

    struct topstack_span_int { int at; int len; int room; };
    struct topstack_table_int { std::vector<int> all; std::vector<topstack_span_int> rows; };

Row i is the `len` elements of `all` from `at` on, with place for `room`. A row without place left moves to the end of `all`, with twice the place.

    t[i][j]                       t.all[t.rows[i].at + j]
    t[i].size(), t.size()         t.rows[i].len, t.rows.size()
    t[i].push_back(x)             topstack_table_push_int(t, i, x)
    t.push_back(v)                topstack_table_add_int(t, v)
    for (auto& r : t) .. r[j] ..  a loop over the numbers of the rows
    const auto& r = t[i];         the number of the row; r[j] is an element of that row
    std::sort(t[i].begin(), ..)   any other use of a row: the row is copied into a vector of its own before the statement, and back after it if it may have changed

No test is added: an index that is not proved is reported, as for a vector. What does not compile afterwards is undone."""
from text_type import is_text
import re, sys
import clang.cindex as cl
from certify_rewrites import K, _walk, _kids, _apply, _indent_at, _mine, _strip, _scalar
from array_rewrites import Unit, _whole, fresh, refused, nid, DEBUG, FUNC
import vector_flow as vf

TK = cl.TypeKind
TEXT = """// rows of any length in one buffer: where each starts, how long it is, and how much place it has
struct topstack_span_@ { int at = 0; int len = 0; int room = 0; };
struct topstack_table_@ {
    std::vector<#> all;
    std::vector<topstack_span_@> rows;
};
"""
FNS = {
    "add": """static void topstack_table_add_@(topstack_table_@& t, const std::vector<#>& row) {
    int n = static_cast<int>(row.size());
    int at = static_cast<int>(t.all.size());
    t.rows.push_back(topstack_span_@{at, n, n});
    for (int k = 0; k < n; k++) { # x = row[k]; t.all.push_back(x); }
}
""",
    "size": """static void topstack_table_size_@(topstack_table_@& t, int n) {
    while (static_cast<int>(t.rows.size()) > n && static_cast<int>(t.rows.size()) > 0) { t.rows.pop_back(); }
    int at = static_cast<int>(t.all.size());
    while (static_cast<int>(t.rows.size()) < n) { t.rows.push_back(topstack_span_@{at, 0, 0}); }
}
""",
    "push": """static void topstack_table_push_@(topstack_table_@& t, int i, # x) {
    int n = t.rows[i].len;
    int from = t.rows[i].at;
    int room = t.rows[i].room;
    int end = static_cast<int>(t.all.size());
    int p = from + n;
    if (n < room && p >= 0 && p < end) {
        t.all[p] = x;
    } else {
        if (p != end) {
            int k = from;
            while (k >= 0 && k < p && k < end) { # y = t.all[k]; t.all.push_back(y); k = k + 1; }
            t.rows[i].at = end;
            for (int j = 0; j < n + 4; j++) { t.all.push_back(x); }
            t.rows[i].room = 2 * n + 4;
        } else {
            t.all.push_back(x);
            t.rows[i].room = n + 1;
        }
    }
    t.rows[i].len = n + 1;
}
""",
    "row": """static void topstack_table_row_@(topstack_table_@& t, int i, std::vector<#>& row) {
    int k = t.rows[i].at;
    int end = k + t.rows[i].len;
    int size = static_cast<int>(t.all.size());
    row.clear();
    while (k >= 0 && k < end && k < size) { # x = t.all[k]; row.push_back(x); k = k + 1; }
}
""",
    "set": """static void topstack_table_set_@(topstack_table_@& t, int i, const std::vector<#>& row) {
    int n = static_cast<int>(row.size());
    int room = t.rows[i].room;
    int size = static_cast<int>(t.all.size());
    if (n > room) {
        t.rows[i].at = size;
        for (int k = 0; k < n; k++) { # x = row[k]; t.all.push_back(x); }
        t.rows[i].room = n;
    } else {
        int p = t.rows[i].at;
        int k = 0;
        while (k < n && p >= 0 && p < size) { # x = row[k]; t.all[p] = x; k = k + 1; p = p + 1; }
    }
    t.rows[i].len = n;
}
""",
    "swap": """static void topstack_table_swap_@(topstack_table_@& t, int i, int j) {
    int a = t.rows[i].at; int b = t.rows[j].at; t.rows[i].at = b; t.rows[j].at = a;
    int c = t.rows[i].len; int d = t.rows[j].len; t.rows[i].len = d; t.rows[j].len = c;
    int e = t.rows[i].room; int f = t.rows[j].room; t.rows[i].room = f; t.rows[j].room = e;
}
""",
    "erase": """static void topstack_table_erase_@(topstack_table_@& t, int i) {
    int n = static_cast<int>(t.rows.size());
    for (int k = i; k < n - 1; k++) {
        int a = t.rows[k + 1].at; t.rows[k].at = a;
        int b = t.rows[k + 1].len; t.rows[k].len = b;
        int c = t.rows[k + 1].room; t.rows[k].room = c;
    }
    t.rows.pop_back();
}
""",
    "clear": """static void topstack_table_clear_@(topstack_table_@& t) {
    t.all.clear(); t.rows.clear();
}
""",
    "copy": """static void topstack_table_copy_@(topstack_table_@& t, const topstack_table_@& from) {
    t.all.clear(); t.rows.clear();
    int rows = static_cast<int>(from.rows.size());
    int size = static_cast<int>(from.all.size());
    for (int i = 0; i < rows; i++) {
        int n = from.rows[i].len;
        int k = from.rows[i].at;
        int end = k + n;
        int at = static_cast<int>(t.all.size());
        t.rows.push_back(topstack_span_@{at, n, n});
        while (k >= 0 && k < end && k < size) { # x = from.all[k]; t.all.push_back(x); k = k + 1; }
    }
}
"""}
PLACE = r"(?:this->)?\w+(?:\.\w+)*"
CHANGERS = {"sort", "stable_sort", "reverse", "fill", "iota", "rotate", "shuffle", "random_shuffle", "partial_sort", "nth_element", "generate", "next_permutation", "prev_permutation", "unique", "remove", "remove_if", "swap", "insert", "erase",
            "assign", "resize", "push_back", "emplace_back", "transform", "copy", "partition", "iter_swap", "operator=", "make_heap", "push_heap", "pop_heap", "replace"}


class Refuse(Exception): pass


def _bare(t):
    t = t.get_canonical()
    return t.get_pointee().get_canonical() if t.kind in (TK.LVALUEREFERENCE, TK.RVALUEREFERENCE) else t


def _table(t):
    """T as text of a std::vector<std::vector<T>>, T a number, a text or a plain struct; else None."""
    from flow import held
    c = _bare(t)
    if not re.match(r"(?:const )?std::vector<std::vector<", c.spelling) or held(t): return None
    e = c.get_template_argument_type(0).get_canonical().get_template_argument_type(0).get_canonical()
    if _scalar(e): return e.spelling
    if re.sub(r"^const ", "", e.spelling) == "topstack::Str": return "topstack::Str"
    if is_text(e.spelling): return "std::string"
    if e.kind == TK.RECORD and re.fullmatch(r"(?:\(anonymous namespace\)::)?\w+", e.spelling): return e.spelling.replace("(anonymous namespace)::", "")
    return None


class Tables:
    def __init__(self, u, T):
        self.u, self.T, self.N = u, T, re.sub(r"\W+", "_", T); self.src = u.src
        self.edits, self.need, self.alias = [], set(), {}            # alias: a variable's hash -> (table, number of the row)
        self.pre, self.post, self.item, self.steps, self.wide = {}, {}, {}, {}, set()                    # statement -> lines; item: a range variable that names an element

    def fn(self, w, *a): self.need.add(w); return f"topstack_table_{w}_{self.N}({', '.join(self.whole(x) for x in a)})"

    def core(self, e):
        e = _strip(e)
        while e.kind in (K.UNEXPOSED_EXPR, K.PAREN_EXPR) and len(_kids(e)) == 1 or e.kind == K.CALL_EXPR and e.referenced is not None and e.referenced.kind == K.CONSTRUCTOR and len(_kids(e)) == 1 and e.extent.start.offset == _kids(e)[0].extent.start.offset: e = _strip(_kids(e)[0])
        return e

    def table(self, e):
        e = self.core(e)
        if e.kind not in (K.DECL_REF_EXPR, K.MEMBER_REF_EXPR) or _table(e.type) != self.T: return None
        t = self.u.text(e).strip()
        return t if re.fullmatch(PLACE, t) else None

    def num(self, e):
        """An index as it is written; `whole` makes an int of it."""
        t = self.out(e).strip(); c = self.core(e).type.get_canonical().kind
        t = t if re.fullmatch(r"[\w.]+", t) else f"({t})"
        if c not in (TK.INT, TK.SHORT, TK.CHAR_S, TK.BOOL) and not re.fullmatch(r"\d+", t): self.wide.add(t)
        return t

    def whole(self, t): return f"static_cast<int>({t.strip('()') if t.startswith('(') and t.count('(') == 1 else t})" if t in self.wide else t

    def row(self, e):
        """(table, number) of the row that the expression e is."""
        e = self.core(e)
        if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in self.alias: return self.alias[e.referenced.hash]
        if e.kind != K.CALL_EXPR: return None
        a = list(e.get_arguments())
        if e.spelling == "operator[]" and len(a) == 2 and (t := self.table(a[0])): return t, self.num(a[1])
        m = _strip(_kids(e)[0]) if _kids(e) else None
        if m is not None and m.kind == K.MEMBER_REF_EXPR and _kids(m) and (t := self.table(_kids(m)[0])):
            if e.spelling == "at" and len(a) == 1: return t, self.num(a[0])
            if e.spelling == "front": return t, "0"
            if e.spelling == "back": return t, f"(static_cast<int>({t}.rows.size()) - 1)"
        return None

    def element(self, r, j, at):
        """t[i][j]; in a loop over j below the row's length, the element that the loop's own place says."""
        n = self.num(j)
        for (t, i, k), (a, b, p) in self.steps.items():
            if (t, i) == r and k == n and a <= at.extent.start.offset < b: return f"{t}.all[{p}]"
        return f"{r[0]}.all[{r[0]}.rows[{r[1]}].at + {n}]"

    def counted(self, c):
        """`for (int j = 0; j < t[i].size(); ++j) { .. t[i][j] .. }`: the element's place is worked out once, at the start of the body."""
        u = self.u; ks = _kids(c); b = ks[-1]; j = r = it = None; test = ks[0] if c.kind == K.WHILE_STMT else ks[1] if len(ks) > 2 else None
        if test is None or b.kind != K.COMPOUND_STMT or u.up(c) is None: return
        for x, _ in _walk(test):
            if x.kind == K.CALL_EXPR and x.spelling == "size" and _kids(x) and _kids(_kids(x)[0]) and (r := self.row(_kids(_kids(x)[0])[0])): break
            if j is None and x.kind == K.DECL_REF_EXPR and x.referenced is not None and x.referenced.kind == K.VAR_DECL: j, it = x.spelling, x.type.get_canonical().kind
        if r is None or j is None or not re.match(rf"\s*\(?\s*(?:static_cast<int>\(|\(int\)\s*)?{j}\)?\s*<\s*(?:static_cast<int>\(|\(int\)\s*)?[\w.\[\]]+\.size\(\)\)?\s*(?:&&.*)?$", u.text(test), re.S): return
        body = u.text(b); t, i = r; head = u.text(c).split("{")[0]
        step = rf"(?:\+\+\s*{j}|{j}\s*\+\+|{j}\s*\+=\s*1)"
        if c.kind == K.WHILE_STMT: rest = re.sub(step + r"\s*;(?=\s*(?:\}}|continue\b))".replace("}}", "}"), "", body)      # it moves on at the end of the body, or before a continue
        elif not re.search(step + r"\s*\)\s*$", head): return
        else: rest = body
        if re.search(rf"(?:\+\+|--)\s*{j}\b|\b{j}\s*(?:\+\+|--|[-+*/%]?=(?!=))", rest): return
        if re.search(r"\.\s*(?:push_back|emplace_back|clear|erase|insert|resize|pop_back|assign)\b|\bswap\b", body) and re.search(rf"\b{re.escape(t.split('.')[-1])}\b\s*(?:\[[^\]]*\])?\s*\.\s*(?:push_back|emplace_back|clear|erase|insert|resize|pop_back|assign)|swap", body): return
        if any(re.search(rf"(?:\+\+|--)\s*{w}\b|\b{w}\s*(?:\+\+|--|[-+*/%]?=(?!=))", body) for w in set(re.findall(r"[A-Za-z_]\w*", i)) - {"static_cast", "int", "size", "rows", "at", "len"}): return
        p = fresh(self.src, "p"); n = j if it == TK.INT else f"static_cast<int>({j})"
        o = b.extent.start.offset + 1; self.steps[(t, i, j)] = (o, b.extent.end.offset, p)
        self.edits.append((o, o, f" int {p} = {t}.rows[{i}].at + {n}; if ({p} < 0 || {p} >= static_cast<int>({t}.all.size())) {{ break; }}"))

    def special(self, e):
        """The new text of the expression e, or None when e itself is nothing of a table's (its parts may be)."""
        u = self.u
        if e.kind == K.DECL_REF_EXPR and e.referenced is not None and e.referenced.hash in self.item: return self.item[e.referenced.hash]
        if e.kind == K.CALL_EXPR:
            a = list(e.get_arguments())
            if e.spelling == "operator[]" and len(a) == 2 and (r := self.row(a[0])): return self.element(r, a[1], e)
            m = _strip(_kids(e)[0]) if _kids(e) else None
            if m is not None and m.kind == K.MEMBER_REF_EXPR and _kids(m):
                o = _kids(m)[0]
                if r := self.row(o):
                    t, i = r
                    if e.spelling in ("size", "length"): return f"{t}.rows[{i}].len"
                    if e.spelling == "empty": return f"({t}.rows[{i}].len == 0)"
                    if e.spelling == "at" and len(a) == 1: return self.element(r, a[0], e)
                    if e.spelling == "front": return f"{t}.all[{t}.rows[{i}].at]"
                    if e.spelling == "back": return f"{t}.all[{t}.rows[{i}].at + {t}.rows[{i}].len - 1]"
                    if u.is_stmt(e):
                        if e.spelling in ("push_back", "emplace_back") and len(a) == 1: return self.fn("push", t, i, self.out(a[0]))
                        if e.spelling == "pop_back": return f"{t}.rows[{i}].len = {t}.rows[{i}].len - 1"
                        if e.spelling == "clear": return f"{t}.rows[{i}].len = 0"
                        if e.spelling == "reserve": return ""
                elif t := self.table(o):
                    if e.spelling == "size": return f"{t}.rows.size()"
                    if e.spelling == "empty": return f"({t}.rows.size() == 0)"
                    if e.spelling in ("back", "front", "at"): return self.whole_row(e)
                    if not u.is_stmt(e): raise Refuse(f"`{e.spelling}`")
                    if e.spelling in ("push_back", "emplace_back"): return self.fn("add", t, self.vector(a[0] if a else None, e))
                    if e.spelling == "pop_back": return self.fn("size", t, f"static_cast<int>({t}.rows.size()) - 1")
                    if e.spelling == "clear": return self.fn("clear", t)
                    if e.spelling == "reserve": return ""
                    real = [x for x in a if u.text(x)]
                    if e.spelling == "resize" and len(real) == 1: return self.fn("size", t, self.num(a[0]))
                    if e.spelling in ("resize", "assign") and len(real) == 2:
                        v = self.vector(a[1], e); k = fresh(self.src, "k"); start = f"{self.fn('clear', t)}; " if e.spelling == "assign" else ""
                        return f"{start}for (int {k} = static_cast<int>({t}.rows.size()); {k} < {self.whole(self.num(a[0]))}; {k}++) {{ {self.fn('add', t, v)}; }}"
                    if e.spelling == "erase" and len(real) == 1 and (p := re.fullmatch(rf"{re.escape(t)}\.c?begin\(\)\s*(?:\+\s*(.+))?", u.text(a[0]).strip())): return self.fn("erase", t, f"static_cast<int>({p[1]})" if p[1] else "0")
                    raise Refuse(f"`{e.spelling}`")
            if e.spelling == "swap" and len(a) == 2 and u.is_stmt(e) and (x := self.row(a[0])) and (y := self.row(a[1])) and x[0] == y[0]: return self.fn("swap", x[0], x[1], y[1])
            if e.spelling == "operator=" and len(a) == 2:
                if r := self.row(a[0]):
                    if not u.is_stmt(e): raise Refuse("a row set in an expression")
                    return self.fn("set", r[0], r[1], self.vector(a[1], e))
                if t := self.table(a[0]):
                    s = self.table(a[1]) or (self.table(list(self.core(a[1]).get_arguments())[0]) if self.core(a[1]).kind == K.CALL_EXPR and self.core(a[1]).spelling == "move" and list(self.core(a[1]).get_arguments()) else None)
                    if s is None or not u.is_stmt(e): raise Refuse("a table's new value")
                    return self.fn("copy", t, s)
            if e.spelling in ("operator==", "operator!=", "operator<", "swap", "move") and any(self.table(x) for x in a): raise Refuse(f"`{e.spelling}` of tables")
        if self.row(e): return self.whole_row(e)
        return None

    def whole_row(self, e):
        """A row used as a whole: a vector of its own for this statement."""
        u = self.u; t, i = self.row(e); st = u.stmt(e)
        if st is None: raise Refuse(f"`{u.text(e)}` in a loop's head")
        key = (st.extent.start.offset, t, i); lines = self.pre.setdefault(st.extent.start.offset, []); name = next((n for k, n in lines if k == key), None)
        if name is None:
            name = fresh(self.src, "row"); lines.append((key, name)); lines.append((None, f"std::vector<{self.T}> {name}; {self.fn('row', t, i, name)};"))
        p = u.up(e); c = e
        while p is not None and p.kind == K.CALL_EXPR and p.referenced is not None and p.referenced.kind == K.CONSTRUCTOR: c, p = p, u.up(p)
        q = p
        if p is not None and p.kind == K.MEMBER_REF_EXPR: q = u.up(p); w = p.spelling
        else: w = None
        mutates = False; x = q
        while x is not None and x.kind.is_expression():                                        # an algorithm or a method that may change it
            if x.kind == K.CALL_EXPR:
                if x.spelling in CHANGERS and (w is not None or x.spelling == "swap"): mutates = True
                if x is q and w is None and x.referenced is not None:
                    ps = list(x.referenced.get_arguments()); k = next((k for k, y in enumerate(x.get_arguments()) if y.extent.start.offset <= e.extent.start.offset < y.extent.end.offset), None)
                    if k is not None and k < len(ps) and ps[k].type.kind == TK.LVALUEREFERENCE and not ps[k].type.get_pointee().is_const_qualified(): mutates = True
            x = u.up(x)
        if mutates:
            if st.kind in (K.RETURN_STMT, K.IF_STMT, K.WHILE_STMT, K.FOR_STMT, K.CXX_FOR_RANGE_STMT, K.SWITCH_STMT): raise Refuse("a row changed in a test")
            self.post.setdefault(st.extent.start.offset, {})[key] = f"{self.fn('set', t, i, name)};"
        return name

    def vector(self, e, at):
        """The name of a vector with the value e, for the statement that `at` is in."""
        st = self.u.stmt(at)
        if st is None: raise Refuse("no place for a row")
        if e is not None:
            c = self.core(e)
            if c.kind == K.CALL_EXPR and c.spelling == "move" and list(c.get_arguments()): c = self.core(list(c.get_arguments())[0])
            if self.row(c): return self.whole_row(c)
            if c.kind == K.DECL_REF_EXPR and vf._is_vec(c.type): return self.out(c)
        n = fresh(self.src, "row"); t = "" if e is None else self.out(e).strip()
        m = re.fullmatch(r"std::vector\s*<[^<>]*(?:<[^<>]*>)?[^<>]*>\s*([({].*[)}])", t, re.S)
        self.pre.setdefault(st.extent.start.offset, []).append((None, f"std::vector<{self.T}> {n}" + ("" if t in ("", "{}", "()") or m and re.fullmatch(r"[({]\s*[)}]", m[1]) else m[1] if m and m[1][0] == "(" else f" = {m[1] if m else t}") + ";"))
        return n

    def out(self, e):
        """The text of e with every use of a table in its new form."""
        s = self.special(e)
        if s is not None: return s
        a, b = e.extent.start.offset, e.extent.end.offset; ps = []
        self.parts(e, ps); t, at = "", a
        for x, w in sorted(ps, key=lambda z: z[0]):
            if x[0] < at: continue
            t += self.src[at:x[0]].decode() + w; at = x[1]
        return t + self.src[at:b].decode()

    def parts(self, e, ps):
        for k in e.get_children():
            if k.extent.start.offset >= k.extent.end.offset or not _mine(k, self.u.path): self.parts(k, ps); continue
            s = self.special(k)
            if s is not None: ps.append(((k.extent.start.offset, k.extent.end.offset), s))
            else: self.parts(k, ps)

    # ---- declarations and loops
    def types(self):
        """Every place where the type itself is written."""
        u = self.u; new = f"topstack_table_{self.N}"
        for d, p in _walk(u.tu.cursor):
            if not _mine(d, u.path): continue
            if d.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and _table(d.type) == self.T:
                t = u.text(d); m = re.match(r"(?:const\s+)?(?:auto|(?:std::)?vector\s*<\s*(?:std::)?vector\s*<[^;=(){}]*?>\s*>|\w+)\s*(?:const\s*)?(&?)\s*" + d.spelling + r"\b", t, re.S)
                if not m: raise Refuse(f"the type of `{d.spelling}`")
                if d.type.kind == TK.LVALUEREFERENCE and d.kind == K.VAR_DECL: raise Refuse("a table under another name")
                if d.kind == K.PARM_DECL and d.type.kind != TK.LVALUEREFERENCE: raise Refuse("a table passed by value")
                if d.kind == K.PARM_DECL and "=" in t: raise Refuse("a default table")
                const = "const " if d.type.kind == TK.LVALUEREFERENCE and d.type.get_pointee().is_const_qualified() else ""
                o = d.extent.start.offset; head = f"{const}{new}{'& ' if m[1] else ' '}{d.spelling}"
                if d.kind != K.VAR_DECL:
                    if t[m.end():].strip() not in ("", "{}"): raise Refuse("a field's first value")
                    self.edits.append((o, d.extent.end.offset, head)); continue
                if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1 or u.fn(d) is None or u.up(p) is None or u.up(p).kind != K.COMPOUND_STMT or re.match(r"\s*static\b", u.text(p)): raise Refuse("declared with others, or at file scope")
                self.start(d, p, head)
            elif d.kind in (K.FUNCTION_DECL, K.CXX_METHOD, K.TYPEDEF_DECL, K.TYPE_ALIAS_DECL):
                t = d.result_type if d.kind in (K.FUNCTION_DECL, K.CXX_METHOD) else d.underlying_typedef_type
                if _table(t) == self.T and d.kind in (K.FUNCTION_DECL, K.CXX_METHOD): raise Refuse("a table as a result")
            elif d.kind in (K.VAR_DECL, K.PARM_DECL, K.FIELD_DECL) and re.search(r"std::vector<std::vector<" + re.escape(self.T.replace("std::string", "std::basic_string<char")) + r"\b", d.type.get_canonical().spelling): raise Refuse("a table inside another type")

    def start(self, d, p, head):
        u = self.u; o, e = _whole(u, p); nl = "\n" + _indent_at(self.src, o); v = d.spelling; self.done.add(nid(p))
        c = next((k for k, _ in _walk(d) if k.kind == K.CALL_EXPR and k.spelling == "vector" and _table(k.type) == self.T and len([x for x in k.get_arguments() if u.text(x)]) > 0), None)
        t = self.src[d.location.offset + len(v.encode()):d.extent.end.offset].decode().strip(); out = [head + ";"]
        if t.startswith("="): t = t[1:].strip()
        lst = next((k for k, _ in _walk(d) if k.kind == K.INIT_LIST_EXPR and _table(k.type) == self.T or k.kind == K.INIT_LIST_EXPR and k.extent.start.offset == d.extent.end.offset - len(t)), None)
        if t in ("", "{}", "()"): pass
        elif t.startswith("{"):
            from lambdas import _split
            if any(x.kind in (K.DECL_REF_EXPR,) and _table(x.type) for x, _ in _walk(d)): raise Refuse("its first rows")
            for r in _split(t[1:-1]):
                n = fresh(self.src, "row"); m = re.fullmatch(r"\w+", r)
                if m: out.append(self.fn("add", v, r) + ";")
                else: out += [f"std::vector<{self.T}> {n}" + (f" = {r};" if r.replace(" ", "") != "{}" else ";"), self.fn("add", v, n) + ";"]
        elif (s := next((self.table(k) for k in _kids(d) if k.kind.is_expression()), None)) and s != v: out.append(self.fn("copy", v, s) + ";")
        elif c is not None:
            a = [x for x in c.get_arguments() if u.text(x)]
            if len(a) == 1: out.append(self.fn("size", v, self.num(a[0])) + ";")
            elif len(a) == 2:
                w = self.vector(a[1], d); k = fresh(self.src, "k"); out.append(f"for (int {k} = 0; {k} < {self.whole(self.num(a[0]))}; {k}++) {{ {self.fn('add', v, w)}; }}")
            else: raise Refuse("its first value")
        else: raise Refuse("its first value")
        self.edits.append((o, e, nl.join(out)))

    def loop(self, c):
        """`for (.. r : t)` and `for (.. x : t[i])`."""
        u = self.u; ks = _kids(c); d = next((k for k in ks if k.kind == K.VAR_DECL), None); b = ks[-1]
        if d is None: return
        m = re.match(r"for\s*\(\s*(const\s+)?([\w:<>, ]+?)\s*(const\s*)?(&{0,2})\s*\b" + re.escape(d.spelling) + r"\s*:\s*", u.text(c)); rng = next((k for k in ks if k.kind.is_expression()), None)
        if rng is None or not m: return
        t, r = self.table(rng), self.row(rng)
        if t is None and r is None: return
        if b.kind != K.COMPOUND_STMT or u.up(c) is None or u.up(c).kind != K.COMPOUND_STMT: raise Refuse("a range for in place")
        o = c.extent.start.offset; ind = _indent_at(self.src, o); k = fresh(self.src, "i"); b0 = b.extent.start.offset
        if t is not None:
            if re.search(rf"\b{re.escape(t)}\s*\.\s*(?:push_back|emplace_back|clear|erase|insert|resize|pop_back)\b", u.text(b)): raise Refuse("a table that changes in its loop")
            self.alias[d.hash] = (t, k); head = f"for (int {k} = 0; {k} < static_cast<int>({t}.rows.size()); {k}++) "
            if m[4] == "" and re.search(rf"\b{d.spelling}\s*(?:\[[^\]]*\]\s*(?:[-+*/%]?=(?!=)|\+\+|--)|\.\s*(?:push_back|pop_back|clear|erase|insert|resize)\b)|(?:sort|reverse|swap)\s*\(\s*{d.spelling}\b", u.text(b)):
                del self.alias[d.hash]; self.edits.append((b0 + 1, b0 + 1, f" std::vector<{self.T}> {d.spelling}; {self.fn('row', t, k, d.spelling)};"))
            self.edits.append((o, b0, head)); return
        i = fresh(self.src, "r"); el = f"{r[0]}.all[{k}]"
        self.edits.append((o, b0, f"int {i} = {self.whole(r[1])};\n{ind}int {i}e = {r[0]}.rows[{i}].at + {r[0]}.rows[{i}].len;\n{ind}for (int {k} = {r[0]}.rows[{i}].at; {k} >= 0 && {k} < {i}e && {k} < static_cast<int>({r[0]}.all.size()); {k}++) "))
        if m[4] and not (m[1] or m[3]): self.item[d.hash] = el
        else: self.edits.append((b0 + 1, b0 + 1, f" {self.T} {d.spelling} = {el};"))

    def members(self, f):
        """A constructor's `adj(n)`, `adj(n, std::vector<int>(m, 0))`: the table is filled first in its body."""
        from array_rewrites import _drop_init
        u = self.u; ks = _kids(f); b = ks[-1]
        for i, x in enumerate(ks[:-1]):
            if x.kind != K.MEMBER_REF or _table(x.type) != self.T: continue
            e = self.core(ks[i + 1]); a = [z for z in e.get_arguments() if u.text(z)] if e.kind == K.CALL_EXPR else [] if e.kind == K.INIT_LIST_EXPR and not _kids(e) else None
            if a is None or len(a) > 2 or b.kind != K.COMPOUND_STMT or "{" in u.text(e): raise Refuse("a constructor's list")
            v, o, nl = x.spelling, b.extent.start.offset + 1, "\n" + _indent_at(self.src, f.extent.start.offset) + "    "; self.edits.append((*_drop_init(self.src, x.extent.start.offset), ""))
            if len(a) == 1:
                if s := self.table(a[0]): self.edits.append((o, o, f"{nl}{self.fn('copy', v, s)};"))
                else: self.edits.append((o, o, f"{nl}{self.fn('size', v, self.num(a[0]))};"))
            elif len(a) == 2:
                n, k, t = fresh(self.src, "row"), fresh(self.src, "k"), u.text(a[1]).strip(); m = re.match(r"(?:std::)?vector\s*<[^()]*>\s*(\(.*\))$", t, re.S)
                if not m and not re.fullmatch(r"\w+", t): raise Refuse("a constructor's list")
                self.edits.append((o, o, f"{nl}std::vector<{self.T}> {n}" + (m[1] if m else f" = {t}") + f";{nl}for (int {k} = 0; {k} < {self.whole(self.num(a[0]))}; {k}++) {{ {self.fn('add', v, n)}; }}"))

    def run(self):
        u = self.u; self.done = set()
        fns = [f for f in u.fns]
        # names of rows first: `auto& r = t[i];`
        for f in fns:
            for d, p in _walk(f):
                if d.kind == K.CXX_FOR_RANGE_STMT and _mine(d, u.path): self.loop(d); continue
                if d.kind != K.VAR_DECL or d.type.kind != TK.LVALUEREFERENCE or p is None or p.kind != K.DECL_STMT or not vf._is_vec(d.type): continue
                e = [k for k in _kids(d) if k.kind.is_expression()]; r = self.row(e[-1]) if e else None
                if r is None: continue
                if len(_kids(p)) != 1: raise Refuse("a row's name declared with others")
                n = fresh(self.src, "r"); self.alias[d.hash] = (r[0], n); self.edits.append((*_whole(u, p), f"int {n} = {self.whole(r[1])};")); self.done.add(nid(p))
        for f in fns:
            for d, _ in _walk(f):
                if d.kind in (K.FOR_STMT, K.WHILE_STMT) and _mine(d, u.path): self.counted(d)
        self.types()
        # then every other use
        def visit(c):
            if nid(c) in self.done: return
            if c.kind == K.CXX_FOR_RANGE_STMT:
                ks = _kids(c)
                if any(self.table(k) or self.row(k) for k in ks if k.kind.is_expression()): visit(ks[-1]); return
            if c.kind == K.VAR_DECL and vf._is_vec(c.type) and c.type.kind != TK.LVALUEREFERENCE and _table(c.type) is None:      # `std::vector<T> v = t[i];`
                e = [k for k in _kids(c) if k.kind.is_expression()]; r = self.row(e[-1]) if e else None; p = u.parent.get(nid(c))
                if r is not None:
                    if p is None or p.kind != K.DECL_STMT or len(_kids(p)) != 1: raise Refuse("a row's copy declared with others")
                    self.edits.append((*_whole(u, p), f"std::vector<{self.T}> {c.spelling}; {self.fn('row', r[0], r[1], c.spelling)};")); return
            if c.kind.is_expression():
                s = self.special(c)
                if s is not None:
                    e = c.extent.end.offset
                    if s == "" and u.is_stmt(c): self.edits.append((*_whole(u, c), "")); return
                    self.edits.append((c.extent.start.offset, e, s)); return
            for k in c.get_children(): visit(k)
        for f in fns:
            if f.kind == K.CONSTRUCTOR: self.members(f)
        for f in fns: visit(next((k for k in _kids(f) if k.kind == K.COMPOUND_STMT), f))
        for st, lines in self.pre.items():
            real = [t for k, t in lines if k is None]; nl = "\n" + _indent_at(self.src, st)
            if real: self.edits.append((st, st, nl.join(real) + nl))
        ends = {x.extent.start.offset: _whole(u, x)[1] for x, p in _walk(u.tu.cursor) if p is not None and p.kind == K.COMPOUND_STMT and _mine(x, u.path)}
        for st, ts in self.post.items(): e = ends[st]; self.edits.append((e, e, " " + " ".join(ts.values())))
        return self.edits


def row_tables(path, flags):
    n = 0; skip = set()
    while n < 6:
        u = Unit(path, flags)
        if u.errs or not re.search(rb"vector\s*<\s*(?:std::)?vector", u.src): return n
        T = next((t for d, _ in _walk(u.tu.cursor) if d.kind in (K.VAR_DECL, K.FIELD_DECL, K.PARM_DECL) and _mine(d, path) and (t := _table(d.type)) and t not in skip), None)
        if T is None: return n
        skip.add(T); t = Tables(u, T)
        if f"topstack_table_{t.N}".encode() in u.src: continue
        try: edits = t.run()
        except Refuse as e:
            if DEBUG: print(f"    [row_tables] of {T}: {e}", file=sys.stderr)
            continue
        need = set(t.need); text = (TEXT + "".join(FNS[k] for k in FNS if k in need)).replace("@", t.N).replace("#", T)
        own = next((d for d in u.tu.cursor.get_children() if _mine(d, path) and d.spelling == T and d.kind in (K.STRUCT_DECL, K.CLASS_DECL) and d.is_definition()), None)
        if own is not None: o = u.src.find(b";", own.extent.end.offset) + 1
        else: o = min((d.extent.start.offset for d in u.tu.cursor.get_children() if _mine(d, path) and d.kind not in (K.USING_DIRECTIVE, K.USING_DECLARATION, K.INCLUSION_DIRECTIVE, K.TYPEDEF_DECL)), default=0)
        new = {}
        for a, b, w in edits: new.setdefault((a, b, w), None)
        # (of edits inside another, only the outer one counts; what goes in at one place keeps its order)
        es = [x for x in new if not any(y is not x and y[0] <= x[0] and x[1] <= y[1] and (y[0], y[1]) != (x[0], x[1]) and y[1] > y[0] and not (x[0] == x[1] == y[0]) for y in new)]
        _apply(path, u.src, sorted([(o, o, ("\n\n" if own is not None else "") + text + "\n")] + es, key=lambda x: (x[0], x[1])))
        if refused(path, u.src, flags, "row_tables"): continue
        n += 1
    return n
