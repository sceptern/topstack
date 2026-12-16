#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/slot_pool.hpp>
#include <topstack/stack.hpp>

// V15: SlotPool. Slots are made, freed and reused (most recently freed first); a freed
// slot stays a valid value (as in Goose's slot_pool), so a stale pointer reads a value of
// the right type, never freed memory.
struct Node {
    int key = 0;
    int count = 0;
    Node* next = nullptr;
};

struct Particle {
    float x = 0.0f;
    float v = 0.0f;
    std::uint8_t alive = 0;
};

void pool_list(int n) {
    topstack::SlotPool<Node> pool;
    Node* head = nullptr;
    int made = 0;
    for (int i = 0; i < n; i++) {
        Node* fresh = pool.make(Node{i % 7, 1, head});
        if (!fresh) return;
        head = fresh;
        made = made + 1;
        if (i % 3 == 2) {
            head = fresh->next;
            pool.free(fresh);
        }
    }
    int sum = 0;
    int len = 0;
    Node* cur = head;
    for (int k = 0; k < 100000; k++) {
        if (cur != nullptr) {
            sum = sum + cur->key;
            len = len + 1;
            cur = cur->next;
        } else {
            break;
        }
    }
    Node* last = pool.make(Node{99, 0, nullptr});
    if (!last) return;
    unsigned long long where = pool.index_of(last);
    std::printf("pool_list: made %d, list %d long, sum %d, reused slot %llu\n", made, len, sum, where);
}

void pool_particles(int n) {
    topstack::SlotPool<Particle> ps;
    topstack::SlotPool<int> ids;
    for (int i = 0; i < n; i++) {
        Particle* p = ps.make(Particle{0.5f * static_cast<float>(i), 1.0f, 1});
        if (!p) return;
        int* id = ids.make(i);
        if (!id) return;
        p->x = p->x + p->v;
        if (i % 2 == 0) {
            ps.free_index(ps.index_of(p));
            ids.free(id);
        }
    }
    int* again = ids.make(-1);
    if (!again) return;
    int got = *again;
    unsigned long long slot = ids.index_of(again);
    std::printf("pool_particles: got %d in slot %llu\n", got, slot);
}
