// V78: a hash map whose class owns Node** table, with a destructor
#include <iostream>
using namespace std;
struct Node { int key; int value; Node* next; Node(int k, int v) : key(k), value(v), next(nullptr) {} };
class HashMap { Node** table; int size; int hashOf(int k) { return k % size; }
 public: HashMap(int n) { size = n; table = new Node*[size]; for (int i = 0; i < size; i++) table[i] = nullptr; }
 ~HashMap() { for (int i = 0; i < size; i++) { Node* e = table[i]; while (e) { Node* p = e; e = e->next; delete p; } } delete[] table; }
 void put(int k, int v) { int h = hashOf(k); Node* e = table[h]; while (e != nullptr) { if (e->key == k) { e->value = v; return; } e = e->next; } Node* n = new Node(k, v); n->next = table[h]; table[h] = n; }
 int get(int k) { int h = hashOf(k); for (Node* e = table[h]; e; e = e->next) if (e->key == k) return e->value; return -1; }
 void remove(int k) { int h = hashOf(k); Node* e = table[h]; Node* p = nullptr; while (e && e->key != k) { p = e; e = e->next; } if (!e) return; if (p) p->next = e->next; else table[h] = e->next; delete e; } };
int main() { HashMap m(7); m.put(1, 10); m.put(8, 80); m.put(1, 11); m.remove(8); cout << m.get(1) << " " << m.get(8) << endl; }
