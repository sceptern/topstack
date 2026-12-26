// a remainder by a size that may be 0
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/str.hpp>
#include <topstack/stack.hpp>
#include <topstack/heap_pool.hpp>
struct E { int k = 0; int v = 0; E* next = nullptr; };
struct ER { E* p = nullptr; };
static void start(topstack::GrowBuf<ER>& b, int n) { for (int i = 0; i < n; ++i) { if (!b.push(ER{nullptr})) std::abort(); } }
static void put(topstack::GrowBuf<ER>& b, int k, int v) { if (b.size() == 0) return; std::size_t i = static_cast<std::size_t>(k) % b.size(); E* e = b[i].p; while (e) { if (e->k == k) { e->v = v; return; } e = e->next; } E* h = b[i].p; E* q = topstack::heap_new<E>(E{k, v, h}); b[i].p = q; }
static int get(topstack::GrowBuf<ER>& b, int k) { std::size_t i = static_cast<std::size_t>(k) % b.size(); E* e = b[i].p; while (e) { if (e->k == k) { return e->v; } e = e->next; } return -1; }
void topstack_main() { topstack::Scope s; topstack::GrowBuf<ER> u; int z = 0; { int z_ = z; if (std::scanf("%d", &z_) != 1) std::abort(); z = z_; } if (z < 0 || z > 1000) return; start(u, z); for (int i = 0; i < 20; i++) { put(u, i, i * i); } int k = get(u, 13); std::printf("%d\n", k); }
int main() { topstack_main(); return 0; }
