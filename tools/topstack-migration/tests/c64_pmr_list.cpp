// The standard library's arena.
#include <iostream>
#include <memory_resource>
#include <vector>
struct Node { int value; Node* next; };
int main() {
    std::pmr::monotonic_buffer_resource pool(1024);
    std::pmr::polymorphic_allocator<Node> alloc(&pool);
    Node* head = nullptr;
    for (int i = 0; i < 10; ++i) {
        Node* n = alloc.allocate(1);
        alloc.construct(n, Node{i, head});
        head = n;
    }
    std::pmr::vector<int> squares(&pool);
    int s = 0;
    for (Node* n = head; n; n = n->next) {
        s += n->value;
        squares.push_back(n->value * n->value);
    }
    for (int x : squares) s += x;
    std::cout << s << std::endl;
}
