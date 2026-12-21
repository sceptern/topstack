#include <cstdio>
#include <topstack/slot_pool.hpp>
#include <topstack/stack.hpp>

// V31: `__restrict` on SlotPool reference parameters (c54 with the hint).

// V26: a SlotPool passed to helper functions by reference.
struct Node {
    int key = 0;
    Node* next = nullptr;
};

// Builds a list of n nodes in the caller's pool, freeing every third one again.
static bool build(topstack::SlotPool<Node>& __restrict pool, int n, int& sum) {
    Node* head = nullptr;
    for (int i = 0; i < n; i++) {
        Node* fresh = pool.make(Node{i, head});
        if (!fresh) return false;
        head = fresh;
        if (i % 3 == 0) {
            head = fresh->next;
            pool.free(fresh);
        }
    }
    Node* cur = head;
    for (int k = 0; k < 100000; k++) {
        if (cur != nullptr) {
            sum = sum + cur->key;
            cur = cur->next;
        } else {
            break;
        }
    }
    return true;
}

static bool fill(topstack::SlotPool<int>& __restrict ids, int n, int& made) {
    for (int i = 0; i < n; i++) {
        int* id = ids.make(i * 3);
        if (!id) return false;
        made = made + 1;
        if (i % 2 == 1) ids.free(id);
    }
    return true;
}

// Passes the pool on to another helper.
static bool fill_twice(topstack::SlotPool<int>& __restrict ids, int n, int& made) {
    if (!fill(ids, n, made)) return false;
    if (!fill(ids, n, made)) return false;
    return true;
}

void pool_params(int n) {
    topstack::SlotPool<Node> pool;
    topstack::SlotPool<int> ids;
    int sum = 0;
    int made = 0;
    if (!build(pool, n, sum)) return;
    if (!build(pool, n, sum)) return;
    if (!fill_twice(ids, n, made)) return;
    int* again = ids.make(-1);
    if (!again) return;
    unsigned long long slot = ids.index_of(again);
    std::printf("pool_params: sum %d, made %d, reused slot %llu\n", sum, made, slot);
}
