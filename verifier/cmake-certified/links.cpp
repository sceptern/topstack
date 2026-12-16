#include <topstack/grow_buf.hpp>
#include <topstack/link8.hpp>
#include <topstack/ref.hpp>
#include <topstack/ref16.hpp>
#include <topstack/stack.hpp>

#include <cstdio>

// A doubly linked list in a GrowBuf with 4-byte and 2-byte self-relative links, and a
// chain made in a Scope whose 1-byte links reach the previous node. Every node is built
// in place, so each link measures its offset from where it lives.
struct Entry {
    int key = 0;
    topstack::OptRef<Entry> next;
    topstack::OptRef16<Entry> prev;
    topstack::OptLink8<Entry> near;
};

static int sum_from(Entry* head) {
    int sum = 0;
    Entry* cur = head;
    while (cur != nullptr) {
        sum = sum + cur->key;
        cur = cur->next.get();
    }
    return sum;
}

void linked_list(int n) {
    topstack::GrowBuf<Entry> entries;
    Entry* head = nullptr;
    for (int i = 0; i < n; i++) {
        Entry* e = entries.push(i * i, head, nullptr, head);
        if (!e) return;
        if (head != nullptr) {
            head->prev = e;
        }
        head = e;
    }
    int forward = sum_from(head);
    int backward = 0;
    if (0 < entries.size()) {
        Entry* back = &entries[0];
        while (back != nullptr) {
            backward += back->key;
            back = back->prev.get();
        }
    }
    std::printf("list %d %d\n", forward, backward);
}

void near_chain(int n) {
    topstack::Scope s;
    Entry* last = topstack::make<Entry>(0, nullptr, nullptr, nullptr);
    if (!last) return;
    for (int i = 0; i < n; i++) {
        Entry* e = topstack::make<Entry>(i + 1, last, nullptr, last);
        if (!e) return;
        last->prev = e;
        last = e;
    }
    int pairs = 0;
    Entry* cur = last;
    while (cur != nullptr) {
        Entry* q = cur->near.get();
        if (q != nullptr) {
            pairs += cur->key + q->key;
        }
        cur = cur->next.get();
    }
    std::printf("chain %d %d\n", n, pairs);
}
