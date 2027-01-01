// Str against std::string: random operations on many strings at once, pointers that must stay
// good while strings grow, Scopes, stale uses, threads.
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <array>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>

#include <cstdio>
#include <random>
#include <sstream>
#include <string>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <unordered_map>
#include <vector>

using topstack::Scope;
using topstack::Str;

static int failures = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); if (++failures > 20) return failures; } } while (0)

static std::string text(const Str& s) { std::string r; for (char c : s) r += c; return r; }
static bool same(const Str& s, const std::string& m) {
    if (s.size() != m.size() || s.empty() != m.empty() || !(s == std::string_view(m)) || text(s) != m) return false;
    std::string p;
    for (unsigned i = 0; i < s.pieces(); ++i) p += s.piece(i);
    if (p != m) return false;
    for (std::size_t i = 0; i < m.size(); i += 1 + m.size() / 7) if (s[i] != m[i]) return false;
    auto r = s.reader();
    for (std::size_t i = 0; i < m.size(); ++i) if (r[i] != m[i] || &r[i] != &s[i]) return false;
    for (std::size_t i = m.size(); i-- > 0;) if (r[i] != m[i]) return false;
    return m.empty() || (s.back() == m.back() && s.front() == m.front());
}
template <class F> static bool stops(F f) {
    std::fflush(stdout);
    const pid_t p = fork();
    if (p == 0) { if (!std::freopen("/dev/null", "w", stderr)) _exit(1);
        f(); _exit(0); }
    int st = 0;
    waitpid(p, &st, 0);
    return WIFSIGNALED(st) && WTERMSIG(st) == SIGABRT;
}

struct Pair { Str s; std::string m; const char* first; };

static int random_ops(unsigned seed, int steps) {
    std::mt19937 r(seed);
    auto word = [&](std::size_t most) { std::string w; for (std::size_t n = r() % (most + 1); n--;) w += char('a' + r() % 3); return w; };
    std::vector<Pair> v;
    v.reserve(100);
    auto add = [&](const std::string& m, bool keep) { Str s = keep ? Str::keep(m) : Str(m); v.push_back({s, m, s.empty() ? nullptr : &s[0]}); };
    for (int i = 0; i < 5; ++i) add(word(20), i % 2);
    for (int k = 0; k < steps; ++k) {
        Pair& p = v[r() % v.size()];
        switch (r() % 20) {
        case 0: case 1: case 2: { char c = char('a' + r() % 26); p.s += c; p.m += c; break; }
        case 3: case 4: { std::string w = word(r() % 8 ? 30 : 5000); p.s += w; p.m += w; break; }
        case 5: { const Pair q = v[r() % v.size()]; if (p.m.size() + q.m.size() < 60000) { p.s += q.s; p.m += q.m; } break; }
        case 6: { std::size_t n = r() % (p.m.size() + 1); if (r() % 3) n = p.m.size() - std::min<std::size_t>(p.m.size(), r() % 20); p.s.truncate(n); p.m.resize(n); break; }
        case 7: if (!p.m.empty()) { p.s.pop_back(); p.m.pop_back(); } break;
        case 8: { std::size_t n = p.m.size() + r() % 300; const bool e = p.m.empty(); p.s.reserve(n); if (e) p.first = nullptr;
                  if (e && n) { std::string w(n, 'x'); p.s += w; p.m += w; CHECK(p.s.pieces() == 1); } break; }
        case 9: if (v.size() < 60) add(word(r() % 5 ? 40 : 3000), r() % 2); break;
        case 10: if (v.size() > 5) { Str dead = p.s; p.s.free(); CHECK(!dead.alive()); p = v.back(); v.pop_back(); continue; } break;
        case 11: { const Pair& q = v[r() % v.size()]; CHECK((p.s == q.s) == (p.m == q.m)); CHECK((p.s < q.s) == (p.m < q.m));
                   CHECK((p.s <=> std::string_view(q.m)) == (p.m <=> q.m)); break; }
        case 12: { std::size_t a = r() % (p.m.size() + 1), n = r() % 50; Str t = p.s.substr(a, n); CHECK(same(t, p.m.substr(a, n))); t.free(); break; }
        case 13: { std::string w = word(4); std::size_t a = r() % (p.m.size() + 2); CHECK(p.s.find(w, a) == p.m.find(w, a)); CHECK(p.s.find('b', a) == p.m.find('b', a)); break; }
        case 14: { const Pair& q = v[r() % v.size()]; Str t = p.s + q.s; CHECK(same(t, p.m + q.m)); CHECK(t.pieces() == 1);
                   Str u = p.s + "<>" ; CHECK(same(u, p.m + "<>")); Str w = "ab" + q.s; CHECK(same(w, "ab" + q.m)); t.free(); u.free(); w.free(); break; }
        case 15: { Str t = p.s.copy(); CHECK(same(t, p.m)); CHECK(t.hash() == p.s.hash()); CHECK(t.view() == p.m); t.free(); break; }
        case 16: { long long n = (long long)r() * (r() % 2 ? 1 : -1); p.s.append_int(n); p.m += std::to_string(n); break; }
        case 17: { Scope s; std::vector<Str> in; for (int i = 0; i < 10; ++i) in.emplace_back(word(50)); p.s += in[3]; p.m += text(in[3]); break; }
        case 18: if (r() % 10 == 0) { p.s.clear(); p.m.clear(); } break;
        case 19: { std::ostringstream o; o << p.s; CHECK(o.str() == p.m); break; }
        }
        if (p.m.empty()) p.first = nullptr;                       // (clear and refill may start elsewhere after reserve)
        else if (!p.first) p.first = &p.s[0];
        CHECK(same(p.s, p.m));
        CHECK(p.m.empty() || &p.s[0] == p.first);                 // nothing moved
        if (k % 64 == 0) for (Pair& q : v) CHECK(same(q.s, q.m));
    }
    for (Pair& q : v) { CHECK(same(q.s, q.m)); if (q.s.alive()) q.s.free(); }
    return failures;
}

int main() {
    CHECK(Str().empty() && Str() == "" && Str().size() == 0 && text(Str()) == "");
    { Scope sc; Str a = "x"; a.append("yz").append(std::string_view("w")).append(a); CHECK(a == "xyzwxyzw"); }
    for (unsigned s = 0; s < 40; ++s) random_ops(s, 3000);
    { Scope sc; for (unsigned s = 100; s < 120; ++s) random_ops(s, 3000); }

    {   // pointers into interleaved strings stay good, whatever grows
        Scope sc;
        Str a = "a", b = "b";
        std::vector<char*> pa, pb;
        for (int i = 1; i < 100000; ++i) {
            a += char('a' + i % 26); b += char('A' + i % 26);
            if (i % 997 == 0) { pa.push_back(&a[std::size_t(i)]); pb.push_back(&b[std::size_t(i)]); }
        }
        for (std::size_t k = 0; k < pa.size(); ++k) { int i = int(k + 1) * 997; CHECK(*pa[k] == char('a' + i % 26) && *pb[k] == char('A' + i % 26) && pa[k] == &a[std::size_t(i)]); }
        CHECK(a.pieces() > 1 && a.pieces() < 25);
        Str f = a.flat();
        CHECK(f == a && f.pieces() == 1 && f.hash() == a.hash());
        CHECK(std::hash<Str>{}(f) == std::hash<std::string>{}([&] { std::string t; for (char ch : f) t += ch; return t; }()) && std::hash<Str>{}(a) == std::hash<Str>{}(f));      // V105: a std::unordered_map keeps its order
        Str one = "x";                                             // alone: a few pieces, from runs used before
        for (int i = 0; i < 1000000; ++i) one += 'y';
        CHECK(one.pieces() < 25 && one.size() == 1000001);
        Str m = "ab"; Str n = m; n += "c";
        CHECK(m == "abc");                                         // the same string
    }
    {   // a reader made before its string's spare room was lent, used after the string grew again
        Scope sc;
        std::vector<Str> v;
        std::vector<Str::Reader> r;
        std::vector<std::size_t> from;
        for (int g = 0; g < 1500; ++g) {
            Str s[8];
            for (int k = 0; k < 700; ++k) for (int j = 0; j < 8; ++j) if (k < 40 + (g * 8 + j) * 37 % 600) s[j] += 'a';
            for (const Str& x : s) { v.push_back(x); from.push_back(x.size()); r.push_back(x.reader()); CHECK(r.back()[x.size() - 1] == 'a'); }
        }
        for (int k = 0; k < 300; ++k) for (Str& x : v) x += '#';
        long wrong = 0;
        for (std::size_t i = 0; i < v.size(); ++i) for (std::size_t k = from[i]; k < v[i].size(); ++k) wrong += &r[i][k] != &v[i][k];
        CHECK(wrong == 0);
    }
    {   // Scopes own what is made in them; keep and free
        Str kept, out;
        { Scope s; Str t = "gone"; out = t; kept = Str::keep("stays"); { Scope in; Str u = "in"; CHECK(u == "in"); } Str w = "after"; CHECK(w == "after" && t == "gone"); }
        CHECK(!out.alive() && kept.alive() && kept == "stays");
        kept.free();
        CHECK(!kept.alive());
        Scope s;                                                   // many short-lived ones: the lists stay small
        for (int i = 0; i < 3000000; ++i) { Str a = "abc"; Str b = "def"; a.free(); b.free(); }
        CHECK(topstack::detail::text::mine().own_room < 100000);
    }
    CHECK(stops([] { Str s = Str::keep("a"); s.free(); (void)s.size(); }));
    CHECK(stops([] { Str s = Str::keep("a"); s.free(); s.free(); }));
    CHECK(stops([] { Str s; { Scope in; s = "in"; } s += 'c'; }));
    CHECK(stops([] { Str s = Str::keep("a"), t = s; s.free(); Str u = Str::keep("b"); (void)u; (void)t[0]; }));
    CHECK(stops([] { Str s = Str::keep("a"); auto r = s.reader(); s.free(); (void)r[0]; }));
    CHECK(stops([] { Str a = "a", b = "b"; for (int i = 0; i < 99; ++i) { a += 'x'; b += 'y'; } (void)a.view(); }));

    {   // append_double: what printf prints, for every kind of number and of digits
        Scope s; std::mt19937_64 r(5); char b[2000];
        for (int i = 0; i < 200000; ++i) {
            const std::uint64_t bits = i % 5 ? r() : std::array<std::uint64_t, 6>{0, 1ull << 63, 0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000000000, 0xffefffffffffffff}[std::size_t(i / 5 % 6)];
            double v; std::memcpy(&v, &bits, sizeof v);
            if (i % 7 == 0) v = double(int(r() % 100000)) / 100;
            const int digits = int(r() % 80) - 9, kept = std::clamp(digits, 0, 60); const bool fixed = r() % 2;
            Str t = "<"; t.append_double(v, digits, fixed); t += '>';
            std::snprintf(b, sizeof b, fixed ? "<%.*f>" : "<%.*g>", kept, v); CHECK(t == b);
            t.free();
        }
        Str t; t.append_double(-1.7976931348623157e308, 60); CHECK(t.size() == 371);
        Str u = "x"; u.append_double(2.5); std::ostringstream o; o << 1.0 / 3; Str w; w.append_double(1.0 / 3, 6, false); CHECK(u == "x2.500000" && u == ("x" + std::to_string(2.5)).c_str() && w == o.str().c_str());
    }
    {   // maps
        Scope s;
        std::unordered_map<Str, int> um; topstack::HashMap<Str, int> hm;
        for (int i = 0; i < 20000; ++i) { Str k = "key"; k.append_int(i % 700); ++um[k]; int at = hm.find_or_put(k, 0); hm.value(at) += 1; }
        CHECK(um.size() == 700 && um[Str("key13")] == 29 && hm.value(hm.find(Str("key13"))) == 29);
    }
    for (int round = 0; round < 5; ++round) {
        std::vector<std::thread> ts;
        for (unsigned i = 0; i < 6; ++i) ts.emplace_back([i] { Scope s; random_ops(1000 + i, 4000); });
        for (auto& t : ts) t.join();
    }
    {   // made here, freed there
        std::vector<Str> v;
        for (int i = 0; i < 5000; ++i) v.push_back(Str::keep(std::string(std::size_t(i % 90), 'q')));
        std::thread([&] { for (Str& s : v) { s += "!"; s.free(); } }).join();
        for (Str& s : v) CHECK(!s.alive());
        random_ops(77, 3000);
    }
    std::puts(failures ? "str_test FAILED" : "str_test passed");
    return failures != 0;
}
