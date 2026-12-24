// V75: methods that return vectors, a class with several constructors and an unused operator=, a
// destructor that only frees nodes, vectors compared, passed on as {...} and looped over straight from a call.
#include <cstdint>
#include <iostream>
#include <queue>
#include <vector>
struct Node { int64_t data; Node* left; Node* right; explicit Node(int64_t d) : data(d), left(nullptr), right(nullptr) {} };
class Tree {
    Node* root{};
    int made;
    Node* insert(Node* at, int64_t d) {
        if (at == nullptr) return new Node(d);
        if (d < at->data) at->left = insert(at->left, d);
        else at->right = insert(at->right, d);
        return at;
    }
    void walk(Node* n, std::vector<int64_t>& out) {
        if (n == nullptr) return;
        walk(n->left, out);
        out.push_back(n->data);
        walk(n->right, out);
    }
 public:
    Tree() : made(0) {}
    explicit Tree(int64_t first) { root = new Node(first); made = 1; }
    Tree& operator=(const Tree& other) { root = other.root; made = other.made; return *this; }
    ~Tree() {
        std::vector<Node*> todo;
        todo.push_back(root);
        while (!todo.empty()) {
            Node* n = todo.back();
            todo.pop_back();
            if (n) { todo.push_back(n->left); todo.push_back(n->right); delete n; }
        }
    }
    void add(int64_t d) { root = insert(root, d); made++; }
    void add_all(const std::vector<int64_t>& ds) { for (int64_t d : ds) add(d); }
    std::vector<int64_t> sorted() { std::vector<int64_t> out; walk(root, out); return out; }
    std::vector<int64_t> levels() {
        std::vector<int64_t> data;
        if (root == nullptr) return data;
        std::queue<Node*> q;
        q.push(root);
        while (!q.empty()) {
            Node* n = q.front();
            data.push_back(n->data);
            q.pop();
            if (n->left != nullptr) q.push(n->left);
            if (n->right != nullptr) q.push(n->right);
        }
        return data;
    }
    int size() const { return made; }
};
int main() {
    Tree a;
    std::cout << a.levels().size() << "\n";
    a.add(4);
    a.add_all({2, 6, 1, 3, 5});
    std::vector<int64_t> want = {1, 2, 3, 4, 5, 6};
    std::cout << (a.sorted() == want ? "sorted" : "wrong") << " " << (a.levels() != want ? "other" : "same") << "\n";
    for (int x : a.levels()) std::cout << x << " ";
    Tree b(9);
    b.add(8);
    std::vector<int64_t> two = b.sorted();
    two = b.levels();
    std::cout << two.size() << b.size() << a.size() << std::endl;
    return 0;
}
