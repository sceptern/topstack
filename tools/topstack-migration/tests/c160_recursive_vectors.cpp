// V105: recursive functions with vectors of their own: they get them from outside, and keep on a stack what they still need.
#include <cstdio>
#include <vector>
struct Node { int data; Node* left; Node* right; };
std::vector<int> walk(Node* n) {
    std::vector<int> out;
    if (n == nullptr) return out;
    std::vector<int> a = walk(n->left);
    std::vector<int> b = walk(n->right);
    for (int x : a) out.push_back(x);
    out.push_back(n->data);
    for (int x : b) out.push_back(x);
    return out;
}
std::vector<int> sorted(std::vector<int> v) {
    if (v.size() < 2) return v;
    std::vector<int> left, right;
    for (size_t i = 0; i < v.size(); i++) { if (i < v.size() / 2) left.push_back(v[i]); else right.push_back(v[i]); }
    left = sorted(left);
    right = sorted(right);
    std::vector<int> out;
    size_t i = 0, j = 0;
    while (i < left.size() && j < right.size()) { if (left[i] <= right[j]) out.push_back(left[i++]); else out.push_back(right[j++]); }
    while (i < left.size()) out.push_back(left[i++]);
    while (j < right.size()) out.push_back(right[j++]);
    return out;
}
bool reach(int n, const std::vector<int>& v) {            // another vector, and the values of the call read the old one
    if (n == 0) return true;
    if (v.empty() || n < 0) return false;
    std::vector<int> rest(v.begin() + 1, v.end());
    if (reach(n - v[0], rest)) return true;
    return reach(n, rest);
}
void halves(int n, int& count, std::vector<int>& out) {   // the number goes another way in each call
    if (n < 2) { out.push_back(n); count++; return; }
    int here = 0;
    for (int i = 0; i < 2; i++) { std::vector<int> part; halves(n / 2 + i * (n % 2), here, part); for (int x : part) out.push_back(x + i); }
    count += here;
}
int main() {
    Node* root = nullptr;
    for (int k : {5, 2, 8, 1, 9, 3}) { Node** p = &root; while (*p) p = k < (*p)->data ? &(*p)->left : &(*p)->right; *p = new Node{k, nullptr, nullptr}; }
    for (int x : walk(root)) printf("%d ", x);
    std::vector<int> v;
    for (int i = 0; i < 20; i++) v.push_back(i * 7 % 13);
    for (int x : sorted(v)) printf("%d ", x);
    std::vector<int> w = {3, 34, 4, 12, 5, 2}, out; int count = 0;
    printf("%d %d %d ", reach(9, w), reach(30, w), (int)w.size());
    halves(13, count, out); printf("%d:", count); for (int x : out) printf(" %d", x);
    printf("\n");
}
