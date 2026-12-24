// V75: a hash table of lists: an array of pointers at file scope, and a vector of pointers as a parameter.
#include <cstdio>
#include <vector>
struct Node { int key; int val; Node* next; };
const int SIZE = 7;
Node* table[SIZE];
int slot(int k) { return k % SIZE; }
void put(int k, int v) {
    int i = slot(k);
    for (Node* n = table[i]; n; n = n->next)
        if (n->key == k) { n->val = v; return; }
    Node* n = new Node{k, v, nullptr};
    n->next = table[i];
    table[i] = n;
}
int get(int k) {
    Node* n = table[slot(k)];
    while (n != nullptr) { if (n->key == k) return n->val; n = n->next; }
    return -1;
}
void collect(std::vector<Node*>& out) {
    for (int i = 0; i < SIZE; i++)
        for (Node* n = table[i]; n; n = n->next) out.push_back(n);
}
int total(const std::vector<Node*>& v) { int s = 0; for (Node* n : v) s += n->val; return s; }
int main() {
    for (int i = 0; i < 20; i++) put(i * 3, i);
    put(6, 100);
    std::vector<Node*> all;
    collect(all);
    printf("%d %d %d %d\n", get(6), get(7), (int)all.size(), total(all));
    if (all.size() > 2) printf("%d\n", all[2]->key);
    return 0;
}
