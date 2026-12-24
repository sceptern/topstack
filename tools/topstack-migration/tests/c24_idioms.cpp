// V74: a priority_queue of pointers and one of ints (equal elements keep libstdc++'s order), a deque
// used as a queue, a constructor that sets its fields in the body, and pointers from ?: and calls.
#include <deque>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

struct Node {
    int id;
    unsigned weight;
    Node *left, *right;
    Node(int id, unsigned weight) {
        left = right = NULL;
        this->id = id;
        this->weight = weight;
    }
};
struct Heavier {
    bool operator()(const Node* const a, const Node* const b) const { return a->weight > b->weight; }
};

Node* pick(Node* a, Node* b, Node* other) { return !a ? b : !b ? a : other; }


void levels(Node* root) {
    deque<Node*> row;
    row.push_back(root);
    while (!row.empty()) {
        Node* n = row.front();
        row.pop_front();
        cout << n->id << ":" << n->weight << " ";
        if (n->left) row.push_back(n->left);
        if (n->right) row.push_back(n->right);
    }
    cout << endl;
}

void smallest(int seed) {
    priority_queue<int, vector<int>, greater<int> > q;
    for (int i = 0; i < 40; i++) { seed = seed * 31 % 101; q.push(seed); }
    for (int i = 0; i < 39; i++) { int v = q.top(); cout << v << " "; q.pop(); }
    cout << q.top() << endl;
}

int main() {
    int weights[] = {3, 1, 1, 2, 3, 1, 2, 2, 1, 1, 3};
    priority_queue<Node*, vector<Node*>, Heavier> heap;
    for (int i = 0; i < 11; i++) heap.push(new Node(i, weights[i]));
    Node* last = NULL;
    while (heap.size() > 1) {
        Node* a = heap.top();
        heap.pop();
        Node* b = heap.top();
        heap.pop();
        Node* top = new Node(100 + (int)heap.size(), a->weight + b->weight);
        top->left = a;
        top->right = b;
        heap.push(top);
        last = top;
    }
    levels(last);
    smallest(7);
    cout << pick(NULL, last, last)->id << endl;
    return 0;
}
