// V76: after db/skiplist.h and util/arena.h of LevelDB (BSD, The LevelDB Authors).
// LevelDB's skip list on a TopStack Scope: the Scope is the arena, topstack::make the placement new.
// A node's tower of links is one small node per level, tied together by `down`, in place of an array of unknown length.
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

struct Node {
    unsigned long long key = 0;
    Node* next = nullptr;      // the next one on this level
    Node* down = nullptr;      // the same key, one level below
};
struct Link { Node* p = nullptr; };

// util/random.h
static unsigned next_random(unsigned& seed) {
    unsigned long long product = static_cast<unsigned long long>(seed) * 16807ull;
    seed = static_cast<unsigned>((product >> 31) + (product & 2147483647ull));
    if (seed > 2147483647u) { seed -= 2147483647u; }
    return seed;
}

static int random_height(unsigned& seed) {
    int height = 1;
    while (height < 12) {
        unsigned r = next_random(seed);
        if (r % 4u != 0u) break;
        height = height + 1;
    }
    return height;
}

// The first node at or after key; prev[level] gets the last one before it on each level.
static Node* find(topstack::GrowBuf<Link>& heads, topstack::GrowBuf<Link>& prev, int height, unsigned long long key) {
    if (height < 1 || height > static_cast<int>(heads.size()) || height > static_cast<int>(prev.size())) std::abort();
    int level = height - 1;
    Node* x = heads[level].p;
    while (true) {
        if (x == nullptr) std::abort();
        Node* next = x->next;
        bool after = false;
        if (next != nullptr) { after = next->key < key; }
        if (after) { x = next; }
        else {
            prev[level].p = x;
            if (level == 0) { return next; }
            level = level - 1;
            x = x->down;
        }
    }
    return nullptr;
}

static bool contains(topstack::GrowBuf<Link>& heads, topstack::GrowBuf<Link>& prev, int height, unsigned long long key) {
    Node* x = find(heads, prev, height, key);
    if (x == nullptr) { return false; }
    return x->key == key;
}

void topstack_main(int n) {
    topstack::Scope arena;
    topstack::GrowBuf<Link> heads;
    topstack::GrowBuf<Link> prev;
    Node* below = nullptr;
    int made = 0;
    while (made < 12) {
        Node* h = topstack::make<Node>(Node{0ull, nullptr, below});
        if (!h) std::abort();
        if (!heads.push(Link{h})) std::abort();
        if (!prev.push(Link{h})) std::abort();
        below = h;
        made = made + 1;
    }
    unsigned seed = 0xdeadbeefu & 0x7fffffffu;
    int height = 1;
    int added = 0;
    unsigned long long x = 88172645463325252ull;
    int i = 0;
    while (i < n) {
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;
        unsigned long long k = x % 1000000007ull;
        bool there = contains(heads, prev, height, k);
        if (!there) {
            int h = random_height(seed);
            if (h > height) {
                int l = height;
                while (l >= 0 && l < h && l < heads.size() && l < prev.size()) { Node* q = heads[l].p; prev[l].p = q; l = l + 1; }
                height = h;
            }
            Node* lower = nullptr;
            int l2 = 0;
            while (l2 < h && l2 < prev.size()) {
                Node* p = prev[l2].p;
                if (p == nullptr) std::abort();
                Node* after = p->next;
                Node* nn = topstack::make<Node>(Node{k, after, lower});
                if (!nn) std::abort();
                p->next = nn;
                lower = nn;
                l2 = l2 + 1;
            }
            added = added + 1;
        }
        i = i + 1;
    }
    int found = 0;
    x = 88172645463325252ull;
    i = 0;
    while (i < n) {
        x ^= x << 13; x ^= x >> 7; x ^= x << 17;
        bool a = contains(heads, prev, height, x % 1000000007ull);
        if (a) { found = found + 1; }
        bool b = contains(heads, prev, height, x % 1000003ull);
        if (b) { found = found + 1; }
        i = i + 1;
    }
    unsigned long long sum = 0;
    unsigned long long last = 0;
    int sorted = 1;
    Node* first = heads[0].p;
    if (first == nullptr) std::abort();
    Node* it = first->next;
    while (it != nullptr) {
        unsigned long long v = it->key;
        if (v < last) { sorted = 0; }
        last = v;
        sum = sum * 31ull + v;
        it = it->next;
    }
    std::printf("%d %d %d %llu\n", added, found, sorted, sum);
}

int main(int argc, char** argv) {
    int n = 20000;
    if (argc > 1) n = std::atoi(argv[1]);
    topstack_main(n);
    return 0;
}
