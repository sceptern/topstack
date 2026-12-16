#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <iostream>

// An object with a constructor, a destructor and methods. The destructor runs at the end
// of the block and on every early return out of it; the mirror runs it in both places.
namespace {
struct Tally {
    int total = 0;
    int calls = 0;
    topstack::GrowBuf<int> seen;
    Tally(int start) {
        total = start;
    }
    ~Tally() {
        calls = 0;
        seen.clear();
    }
    bool add(int v) {
        if (!seen.push(v)) return false;
        if (__builtin_add_overflow(total, v, &total)) return false;
        calls = calls + 1;
        return true;
    }
    int last() {
        int r = -1;
        int n = calls - 1;
        if (n >= 0 && n < seen.size()) {
            r = seen[n];
        }
        return r;
    }
    void reset() {
        total = 0;
    }
};
}

void tally_demo(int n, int start) {
    Tally t(start);
    for (int k = 0; k < n; ++k) {
        if (!t.add(k)) return;
        if (t.calls > 5) {
            t.reset();
        }
    }
    int got = t.last();
    if (got < 0) {
        return;
    }
}
// A linked list whose nodes live in a GrowBuf: each node holds a pointer to the node
// pushed before it. The pointer is stored in TopStack memory and read back.
struct Node {
    int value = 0;
    Node* next = nullptr;
};

void list_sum(int n) {
    topstack::GrowBuf<Node> nodes;
    Node* head = nullptr;
    for (int i = 0; i < n; i++) {
        Node* p = nodes.push(Node{i, head});
        if (!p) return;
        head = p;
    }
    int sum = 0;
    Node* cur = head;
    while (cur != nullptr) {
        sum = sum + cur->value;
        cur = cur->next;
    }
    if (1 < nodes.size()) {
        nodes[1].next = nullptr;
        Node* second = nodes[1].next;
        if (second != nullptr) {
            sum = sum + second->value;
        }
    }
}
// A string literal as a local constant char array: indexed under a bounds check and
// measured with sizeof (which counts the terminating zero).
void greet(int times) {
    const char hello[] = "hello, world";
    topstack::GrowBuf<char> out;
    int n = sizeof(hello);
    for (int t = 0; t < times; ++t) {
        for (int i = 0; i < n; ++i) {
            if (i < sizeof(hello)) {
                char c = hello[i];
                if (c != 'o') {
                    if (!out.push(c)) return;
                }
            }
        }
    }
    int k = times - 1;
    if (k < sizeof(hello)) {
        char last = hello[k];
    }
}
