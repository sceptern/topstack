// Str (topstack/str.hpp) against std::string, the same work for both.
//   g++ -std=c++20 -O2 -I include bench/str.cpp -o str && ./str
// Each row runs in a process of its own: best time of 7 and the peak memory.
#include <topstack/stack.hpp>
#include <topstack/str.hpp>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <string>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <unordered_map>
#include <vector>

using topstack::Str;
using std::string;
static volatile long sink;

static string make(std::string_view s, string*) { return string(s); }
static Str make(std::string_view s, Str*) { return Str(s); }
static void end(string&) {}
static void end(Str& s) { s.free(); }
static void num(string& s, long v) { s += std::to_string(v); }
static void num(Str& s, long v) { s.append_int(v); }
template <class S> static S mk(std::string_view s) { return make(s, static_cast<S*>(nullptr)); }

static const char kText[] = "the quick brown fox jumps over the lazy dog and keeps running through the long wet grass until night "
                            "falls and the rain begins, then it finds a hole under an old oak tree and sleeps there until morning comes";

template <class S, int N> static void make_drop() {        // one string at a time
    long t = 0;
    for (int i = 0; i < 20000000; ++i) { S s = mk<S>({kText + (i & 7), N}); t += s[std::size_t(i % N)]; end(s); }
    sink = t;
}
template <class S, int N> static void make_many() {        // 1M alive at once, then all freed
    topstack::Scope sc;
    std::vector<S> v;
    v.reserve(1000000);
    for (int i = 0; i < 1000000; ++i) v.push_back(mk<S>({kText + (i & 7), N}));
    long t = 0;
    for (const S& s : v) t += s[std::size_t(N / 2)];
    sink = t;
}
template <class S> static void build_chars() {             // 1000 strings of 20000 letters, one by one
    for (int k = 0; k < 1000; ++k) { S s; for (int i = 0; i < 20000; ++i) s += char('a' + i % 26); sink = long(s.size()); end(s); }
}
template <class S> static void build_words() {             // 200 k lines of 12 words and numbers
    for (int k = 0; k < 200000; ++k) { S s; for (int i = 0; i < 12; ++i) { s += "field"; num(s, i * k); s += ','; } sink = long(s.size()); end(s); }
}
template <class S> static void build_together() {          // 1000 strings growing in turns
    for (int r = 0; r < 10; ++r) {
        topstack::Scope sc;
        std::vector<S> v(1000);
        for (int i = 0; i < 2000; ++i) for (S& s : v) s += char('a' + i % 26);
        long t = 0;
        for (S& s : v) t += long(s.size());
        sink = t;
    }
}
template <class S, bool Pieces> static S big() {
    if constexpr (Pieces) {                                // grown next to another one
        S s, o;
        for (int i = 0; i < 1000000; ++i) { s += char('a' + i % 26); o += 'x'; }
        return s;
    } else { string m; for (int i = 0; i < 1000000; ++i) m += char('a' + i % 26); return mk<S>(m); }
}
template <class S, bool Pieces> static void index() {
    topstack::Scope sc;
    S s = big<S, Pieces>();
    long t = 0;
    for (int r = 0; r < 100; ++r) for (std::size_t i = 0; i < s.size(); ++i) t += s[i] == 'e';
    sink = t;
}
template <class S, bool Pieces> static void read() {
    topstack::Scope sc;
    S s = big<S, Pieces>();
    long t = 0;
    for (int r = 0; r < 100; ++r) {
        const std::size_t n = s.size();
        if constexpr (std::is_same_v<S, Str>) { auto q = s.reader(); for (std::size_t i = 0; i < n; ++i) t += q[i] == 'e'; }
        else for (std::size_t i = 0; i < n; ++i) t += s[i] == 'e';
    }
    sink = t;
}
template <class S, bool Pieces> static void iterate() {
    topstack::Scope sc;
    S s = big<S, Pieces>();
    long t = 0;
    for (int r = 0; r < 100; ++r) for (char c : s) t += c == 'e';
    sink = t;
}
template <class S> static void concat() {
    topstack::Scope sc;
    S a = mk<S>("user:"), b = mk<S>("12345678"), c = mk<S>(":a longer name behind it");
    for (int i = 0; i < 10000000; ++i) { S t = a + b; S u = t + c; sink = long(u.size()); end(t); end(u); }
}
template <class S, int N> static void sort() {
    topstack::Scope sc;
    std::vector<S> v;
    unsigned x = 1;
    for (int i = 0; i < 300000; ++i) { string m; for (int k = 0; k < N; ++k) { x = x * 1103515245u + 12345u; m += char('a' + (x >> 16) % 26); } v.push_back(mk<S>(m)); }
    std::sort(v.begin(), v.end());
    sink = v[7][0];
}
template <class S, bool Top> static void count_words() {   // 3M lookups of 100k different keys
    topstack::Scope sc;
    std::vector<S> k;
    for (int i = 0; i < 100000; ++i) { string m = "key:"; m += std::to_string(i * 7919L); k.push_back(mk<S>(m)); }
    unsigned x = 1;
    if constexpr (Top) {
        topstack::HashMap<S, int> m;
        for (int i = 0; i < 3000000; ++i) { x = x * 1103515245u + 12345u; m.value(m.find_or_put(k[(x >> 8) % 100000], 0)) += 1; }
        sink = long(m.size());
    } else {
        std::unordered_map<S, int> m;
        for (int i = 0; i < 3000000; ++i) { x = x * 1103515245u + 12345u; ++m[k[(x >> 8) % 100000]]; }
        sink = long(m.size());
    }
}
template <class S> static void split() {                   // a text cut into words, all kept
    topstack::Scope sc;
    string text;
    for (int i = 0; i < 20000; ++i) { text += kText; text += ' '; }
    for (int r = 0; r < 3; ++r) {
        topstack::Scope in;
        std::vector<S> w;
        for (std::size_t i = 0; i < text.size();) { std::size_t j = text.find(' ', i); w.push_back(mk<S>(std::string_view(text).substr(i, j - i))); i = j + 1; }
        long t = 0;
        for (const S& s : w) t += long(s.size());
        sink = t + long(w.size());
    }
}
template <class S> static void replace() {                 // 200k alive; 10M times one is replaced by another length
    static std::vector<S>* v = nullptr;                    // (kept from run to run, as in a server)
    static string big(400, 'v');
    unsigned x = 1;
    auto next = [&] { x = x * 1103515245u + 12345u; return (x >> 8); };
    if (!v) { v = new std::vector<S>; for (int i = 0; i < 200000; ++i) v->push_back(mk<S>(std::string_view(big).substr(0, next() % 200))); }
    long t = 0;
    for (int i = 0; i < 10000000; ++i) {
        S& s = (*v)[next() % 200000];
        t += long(s.size());
        end(s);
        s = mk<S>(std::string_view(big).substr(0, next() % 200));
    }
    sink = t;
}
struct Res { double ms; double mb; };
static Res run(void (*f)()) {
    int p[2];
    if (pipe(p)) std::abort();
    if (fork() == 0) {
        double best = 1e30;
        for (int i = 0; i < 7; ++i) {
            auto a = std::chrono::steady_clock::now();
            f();
            best = std::min(best, std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - a).count());
        }
        rusage u;
        getrusage(RUSAGE_SELF, &u);
        Res r{best, double(u.ru_maxrss) / 1024};
        if (write(p[1], &r, sizeof r) != long(sizeof r)) _exit(1);
        _exit(0);
    }
    Res r{};
    if (read(p[0], &r, sizeof r) != long(sizeof r)) std::abort();
    close(p[0]); close(p[1]);
    int st;
    wait(&st);
    return r;
}
static void row(const char* name, void (*a)(), void (*b)()) {
    const Res x = run(a), y = run(b);
    std::printf("%-42s %8.1f %8.1f   %5.2fx   %7.1f %7.1f\n", name, x.ms, y.ms, y.ms / x.ms, x.mb, y.mb);
    std::fflush(stdout);
}
#define ROW(name, ...) row(name, __VA_ARGS__)
int main() {
    std::printf("%-42s %8s %8s   %6s   %7s %7s\n", "", "string", "Str", "time", "string", "Str");
    std::printf("%-42s %8s %8s   %6s   %7s %7s\n", "", "ms", "ms", "Str/st", "MB", "MB");
    ROW("make and drop, 8 letters, 20M", make_drop<string, 8>, make_drop<Str, 8>);
    ROW("make and drop, 40 letters, 20M", make_drop<string, 40>, make_drop<Str, 40>);
    ROW("make 1M and keep, 8 letters", make_many<string, 8>, make_many<Str, 8>);
    ROW("make 1M and keep, 40 letters", make_many<string, 40>, make_many<Str, 40>);
    ROW("make 1M and keep, 100 letters", make_many<string, 100>, make_many<Str, 100>);
    ROW("append letters, 20M", build_chars<string>, build_chars<Str>);
    ROW("append words and numbers, 200k lines", build_words<string>, build_words<Str>);
    ROW("1000 growing in turns, 20M letters", build_together<string>, build_together<Str>);
    ROW("s[i] over 1 MB, x100", index<string, false>, index<Str, false>);
    ROW("s[i] over 1 MB, x100, in pieces", index<string, true>, index<Str, true>);
    ROW("reader over 1 MB, x100", read<string, false>, read<Str, false>);
    ROW("reader over 1 MB, x100, in pieces", read<string, true>, read<Str, true>);
    ROW("for (char c : s) 1 MB, x100", iterate<string, false>, iterate<Str, false>);
    ROW("for (char c : s) 1 MB, x100, in pieces", iterate<string, true>, iterate<Str, true>);
    ROW("a + b + c, 10M", concat<string>, concat<Str>);
    ROW("sort 300k, 10 letters", sort<string, 10>, sort<Str, 10>);
    ROW("sort 300k, 40 letters", sort<string, 40>, sort<Str, 40>);
    ROW("unordered_map, 3M lookups", count_words<string, false>, count_words<Str, false>);
    ROW("unordered_map / HashMap, 3M lookups", count_words<string, false>, count_words<Str, true>);
    ROW("replace one of 200k at random, 10M", replace<string>, replace<Str>);
    ROW("split text into 780k words, x3", split<string>, split<Str>);
}
