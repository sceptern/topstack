// V94: an entry found in a table of chains is unlinked and deleted
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int v = 0;
    Node* next = nullptr;
};
struct Slot {
    Node* p = nullptr;
};
static bool erase(topstack::GrowBuf<Slot>& t, int k) {
    if (t.size() == 0) {
        return false;
    }
    std::size_t i = static_cast<std::size_t>(static_cast<unsigned>(k)) % t.size();
    Node* prev = nullptr;
    Node* e = t[i].p;
    while (e != nullptr) {
        Node* nx = e->next;
        if (e->v == k) {
            if (prev == nullptr) {
                t[i].p = nx;
            } else {
                prev->next = nx;
            }
            topstack::heap_delete(e);
            return true;
        }
        prev = e;
        e = nx;
    }
    return false;
}
static void insert(topstack::GrowBuf<Slot>& t, int k) {
    if (t.size() == 0) {
        return;
    }
    std::size_t i = static_cast<std::size_t>(static_cast<unsigned>(k)) % t.size();
    Node* first = t[i].p;
    Node* n = topstack::heap_new<Node>(Node{k, first});
    t[i].p = n;
}
void topstack_main() {
    topstack::Scope s;
    topstack::GrowBuf<Slot> t;
    for (int j = 0; j < 8; j++) {
        if (!t.push(Slot{nullptr})) return;
    }
    int r = 0;
    for (int j = 0; j < 100; j++) {
        insert(t, j);
        if (j > 4) {
            bool gone = erase(t, j - 4);
            if (gone) {
                r = r + 1;
            }
        }
    }
    std::printf("%d\n", r);
}
int main() {
    topstack_main();
    return 0;
}
