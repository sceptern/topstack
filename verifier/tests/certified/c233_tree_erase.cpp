// V94: the usual recursive search tree: erase deletes the node
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct Node {
    int k = 0;
    Node* l = nullptr;
    Node* r = nullptr;
};
static Node* insert(Node* t, int k) {
    if (!t) {
        Node* n = topstack::heap_new<Node>(Node{k, nullptr, nullptr});
        return n;
    }
    if (k < t->k) {
        Node* a = insert(t->l, k);
        t->l = a;
    }
    if (k > t->k) {
        Node* b = insert(t->r, k);
        t->r = b;
    }
    return t;
}
static int smallest(Node* t) {
    if (!t) return 0;
    Node* m = t;
    Node* n = m->l;
    while (n) {
        m = n;
        n = m->l;
    }
    return m->k;
}
static Node* erase(Node* t, int k) {
    if (!t) return nullptr;
    if (k < t->k) {
        Node* a = erase(t->l, k);
        t->l = a;
        return t;
    }
    if (k > t->k) {
        Node* b = erase(t->r, k);
        t->r = b;
        return t;
    }
    Node* l = t->l;
    Node* r = t->r;
    if (!l) {
        topstack::heap_delete(t);
        return r;
    }
    if (!r) {
        topstack::heap_delete(t);
        return l;
    }
    int mk = smallest(r);
    t->k = mk;
    Node* c = erase(r, mk);
    t->r = c;
    return t;
}
static int count(Node* t) {
    if (!t) return 0;
    int a = count(t->l);
    int b = count(t->r);
    return a + b + 1;
}
void topstack_main() {
    topstack::Scope s;
    Node* root = nullptr;
    int x = 7;
    for (int i = 0; i < 2000; i++) {
        x = (x * 31 + 11) % 97;
        root = insert(root, x);
        x = (x * 17 + 5) % 97;
        root = erase(root, x);
    }
    int n = count(root);
    std::printf("%d\n", n);
}
int main() {
    topstack_main();
    return 0;
}
