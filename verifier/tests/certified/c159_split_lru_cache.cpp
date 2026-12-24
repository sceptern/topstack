// V74: a least-recently-used cache: pointers from Goose, the map's index from the bounds prover. Entry 0 is the ring's start.
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/hash_map.hpp>
#include <topstack/stack.hpp>
struct Entry { int key = 0; int value = 0; int slot = 0; Entry* prev = nullptr; Entry* next = nullptr; };

static void to_front(Entry* ring, Entry* e) {
    if (ring == nullptr || e == nullptr) return;
    Entry* p = e->prev;
    Entry* n = e->next;
    if (p != nullptr && n != nullptr) { p->next = n; n->prev = p; }
    Entry* first = ring->next;
    if (first == nullptr) return;
    e->prev = ring;
    e->next = first;
    first->prev = e;
    ring->next = e;
}
static bool touch(topstack::GrowBuf<Entry>& entries, topstack::HashMap<int, int>& where, Entry* ring, int key, int& got) {
    int at = where.get_or(key, -1);
    if (at < 0 || at >= static_cast<int>(entries.size())) return false;
    Entry* e = &entries[at];
    got = e->value;
    to_front(ring, e);
    return true;
}
static bool put(topstack::GrowBuf<Entry>& entries, topstack::HashMap<int, int>& where, Entry* ring, int cap, int key, int value) {
    int slot = static_cast<int>(entries.size());
    if (slot <= cap) {
        Entry* fresh = entries.push(Entry{key, value, slot, nullptr, nullptr});
        if (!fresh) return false;
        if (!where.put(key, slot)) return false;
        to_front(ring, fresh);
        return true;
    }
    if (ring == nullptr) return true;
    Entry* old = ring->prev;                   // full: the oldest entry's slot is used again
    if (old == nullptr) return true;
    where.remove(old->key);
    old->key = key;
    old->value = value;
    int again = old->slot;
    if (!where.put(key, again)) return false;
    to_front(ring, old);
    return true;
}
void run(int cap, int n) {
    topstack::GrowBuf<Entry> entries;
    topstack::HashMap<int, int> where;
    Entry* ring = entries.push(Entry{0, 0, 0, nullptr, nullptr});
    if (!ring) return;
    ring->prev = ring;
    ring->next = ring;
    unsigned x = 12345;
    long long sum = 0;
    for (int i = 0; i < n; i++) {
        x = x * 1664525u + 1013904223u;
        int key = static_cast<int>((x >> 8) & 8191);
        int v = 0;
        bool hit = touch(entries, where, ring, key, v);
        if (hit) { sum += v; } else { if (!put(entries, where, ring, cap, key, i)) return; }
    }
    int left = static_cast<int>(where.size());
    std::printf("%lld %d\n", sum, left);
}
int main(int argc, char** argv) { int n = argc > 1 ? std::atoi(argv[1]) : 20000; run(4000, n); return 0; }
