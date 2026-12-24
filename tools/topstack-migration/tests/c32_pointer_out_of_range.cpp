// V75: `a[k]` in a vector of pointers with any k: reported, and no test is added.
#include <cstdio>
#include <vector>
struct Node { int v; Node* next; };
int main() {
    std::vector<Node*> a;
    for (int i = 0; i < 4; i++) a.push_back(new Node{i, nullptr});
    int k = 0;
    if (std::scanf("%d", &k) != 1) return 1;
    Node* n = a[k];
    if (n != nullptr) std::printf("%d\n", n->v);
    return 0;
}
