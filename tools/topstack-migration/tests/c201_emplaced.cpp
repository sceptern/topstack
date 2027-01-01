// V105: several values emplaced into a plain struct whose fields have other number types.
#include <cstdio>
#include <string>
#include <vector>
#include <cstdint>
struct S { std::string text; uint32_t at; std::string sep; };
struct P { int a; double b; };
static std::vector<S> cut(const std::string& t) { std::vector<S> r; for (std::size_t i = 0; i + 1 < t.size(); i += 2) r.emplace_back(t.substr(i, 2), i, "x"); return r; }
int main() { std::vector<P> v; int k = 3; v.emplace_back(k, k); v.emplace_back(1, 2.5); for (const S& s : cut("abcdef")) std::printf("%s %u %s\n", s.text.c_str(), s.at, s.sep.c_str()); std::printf("%d %.1f %.1f\n", v[0].a, v[0].b, v[1].b); }
