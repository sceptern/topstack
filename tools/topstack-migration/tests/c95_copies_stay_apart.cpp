// V100: a copy of a struct or a vector with texts is a copy: changing one leaves the other alone
#include <algorithm>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <string>
#include <vector>

namespace u1 {
struct R{ std::string a; int n; }; static void show(const std::vector<R>& v){ for (const auto& r : v) std::cout << r.a << r.n << ";"; std::cout << "\n"; } static void run(){ std::vector<R> v; R r{"q",1}; v.push_back(r); r.a += "w"; v.push_back(r); r.a += "e"; v.push_back({r.a,3}); r.a += "z"; std::string s="s"; v.push_back(R{s,4}); s += "t"; show(v); std::vector<R> w = v; w[0].a += "!"; show(v); show(w); R b = v[1]; b.a[0]=90; show(v); std::cout << b.a << r.a << s << "\n"; }
}

namespace u2 {
static void add(std::string& s){ s += "+"; } static void run(){ std::vector<std::string> g; std::string x="m"; g.push_back(x); x += "n"; g.push_back(x); std::vector<std::string> h = g; add(g[0]); for (auto& r : h) r += "h"; std::string k = g[1]; k += "k"; auto l = h; l[0] = "l"; l[1].push_back(76); for (auto& r : g) std::cout << r << " "; for (auto& r : h) std::cout << r << " "; for (auto r : l) { r += "?"; std::cout << r << " "; } for (auto& r : l) std::cout << r << " "; std::cout << x << k << "\n"; g.resize(5, x); g[4] += "5"; for (auto& r : g) std::cout << r << ","; std::cout << "\n"; }
}

namespace u3 {
static std::string pad(std::string s, int n){ while ((int)s.size()<n) s += "."; return s; } static std::string keep(const std::string& s){ return s; } static void run(){ std::string a="ab"; std::string b=pad(a,5); std::string c=keep(a); c += "c"; std::cout << a << b << c << "\n"; std::cout.width(6); std::cout << a << "|\n"; std::cout << std::setw(6); std::cout << b << "|\n"; std::string d[2]={a,b}; d[0]+="d"; std::cout << a << d[0] << d[1] << "\n"; std::swap(a,b); a += "s"; std::cout << a << b << "\n"; std::map<std::string,std::string> m; m["k"]=a; a += "2"; m["j"]=m["k"]; m["j"] += "j"; for (auto& p : m) std::cout << p.first << p.second << " "; std::cout << a << "\n"; }
}

namespace s2 {
static void run(){ std::vector<std::string> g(4, std::string(6, 46)); g[1][2]=35; g[3][5]=35; for (const auto& r : g) std::cout << r << "\n"; for (auto r : g) { r[0]=33; std::cout << r << "\n"; } }
}
int main() {
    u1::run();
    u2::run();
    u3::run();
    s2::run();
}
