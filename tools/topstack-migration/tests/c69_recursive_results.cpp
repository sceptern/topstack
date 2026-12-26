#include <algorithm>
#include <iostream>
#include <utility>
struct Node { int v; Node* left; Node* right; Node(int x) : v(x), left(nullptr), right(nullptr) {} };
struct Info { bool balanced; int height; };
Node* build(int lo, int hi) { if (lo >= hi) return nullptr; int m = (lo + hi) / 2; Node* n = new Node(m); n->left = build(lo, m); n->right = build(m + 1, hi); return n; }
std::pair<int, int> diameter(Node* n) {
    if (!n) return {0, 0};
    std::pair<int, int> l = diameter(n->left);
    std::pair<int, int> r = diameter(n->right);
    int h = 1 + std::max(l.first, r.first);
    return {h, std::max(l.first + r.first, std::max(l.second, r.second))};
}
Info check(Node* n) {
    Info out = {true, 0};
    if (n == nullptr) return out;
    Info l = check(n->left), r = check(n->right);
    out.height = 1 + (l.height > r.height ? l.height : r.height);
    int d = l.height - r.height;
    out.balanced = l.balanced && r.balanced && d <= 1 && d >= -1;
    return out;
}
int main() {
    Node* t = build(0, 20);
    std::pair<int, int> d = diameter(t);
    Info i = check(t);
    std::cout << d.first << " " << d.second << " " << i.balanced << " " << i.height << "\n";
    Node* last = t; while (last->right) last = last->right;
    last->right = new Node(100); last->right->right = new Node(101);
    i = check(t);
    std::cout << diameter(t).second << " " << i.balanced << "\n";
}
