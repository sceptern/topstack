// V106: a pointer to const keeps its const where its type decides which function is called.
#include <cstdio>
#include <string>
#include <vector>
struct Value { int k = 0; Value() {} Value(const char*) { k = 1; } template <class T> Value(T*) { k = 2; } };
struct Node { int n = 3; };
static int which(Node*) { return 1; }
static int which(const Node*) { return 2; }
static int only(const Node* p) { return p->n; }
int main() {
    std::vector<int> v;
    const char * text = "abcmango";
    Value a(text);
    Node node;
    const Node* p = &node;
    const Node* q = &node;
    v.push_back(a.k); v.push_back(Value(text).k); v.push_back(which(p)); v.push_back(only(q));
    for (std::size_t i = 0; i < v.size(); i++) std::printf("%d ", v[i]);
    std::printf("%s\n", text);
}
