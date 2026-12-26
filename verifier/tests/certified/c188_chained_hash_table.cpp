// V86: a chained hash table: the row is a remainder by the table's size, which is tested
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
static int get(topstack::GrowBuf<ER>& b, int k) { if (b.size() == 0) return -1; std::size_t i = static_cast<std::size_t>(k) % b.size(); E* e = b[i].p; while (e) { if (e->k == k) { return e->v; } e = e->next; } return -1; }
static int pick(int a, int z) { return a % z; }
void topstack_main() { topstack::Scope s; topstack::GrowBuf<ER> u; start(u, 7); for (int i = 0; i < 20; i++) { put(u, i, i * i); } int z = 0; { int z_ = z; if (std::scanf("%d", &z_) != 1) std::abort(); z = z_; } if (z <= 0) return; int kk = pick(13, z); int k = get(u, kk); std::printf("%d\n", k); }
int main() { topstack_main(); return 0; }
