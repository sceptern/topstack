// V101: pointers and plain objects of the whole file are handed to the functions, methods and constructors that use them.
#include <iostream>
struct Item { int v; Item* next; };
Item* head;
struct Stats { int n; int sum; void add(int v) { n++; sum += v; } };
Stats st;
class Bag {
public:
    int puts;
    Bag() { head = NULL; puts = 0; }
    void put(int v) { Item* i = new Item; i->v = v; i->next = head; head = i; st.add(v); puts++; }
    int count(void) const { int k = 0; for (Item* p = head; p; p = p->next) k++; return k; }
};
int total(void);
int depth(Item* p) { if (!p) return 100; return 1 + depth(p->next); }
int total(void) { int s = 0; for (Item* p = head; p; p = p->next) s += p->v; return s; }
int main() {
    Bag b;
    for (int i = 0; i < 6; ++i) b.put(i * i);
    std::cout << b.count() << " " << b.puts << " " << total() << " " << st.n << " " << st.sum << " " << depth(head) << "\n";
    return 0;
}
