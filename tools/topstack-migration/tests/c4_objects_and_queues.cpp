// V63/V64: a list class whose methods make and unlink nodes, a breadth-first walk with a
// std::queue of node pointers, and pointer comparisons.
#include <cstdio>
#include <queue>

struct Node {
    int val;
    Node *left, *right;
    Node(int v) : val(v), left(NULL), right(NULL) {}
};

class Ring {
 public:
    Node *head;
    Node *tail;
    Ring() { head = tail = NULL; }
    ~Ring() {
        while (head != NULL) pop();
    }
    void push(int v) {
        Node *n = new Node(v);
        if (head == NULL) {
            head = tail = n;
            return;
        }
        tail->right = n;
        tail = n;
    }
    void pop() {
        if (head == NULL) return;
        Node *old = head;
        if (head == tail) {
            head = tail = NULL;
        } else {
            head = head->right;
        }
        delete old;
    }
    void print() {
        for (Node *p = head; p != NULL; p = p->right) {
            printf("%d ", p->val);
            if (p == tail) break;
        }
        printf("\n");
    }
};

static void bfs(Node *root) {
    std::queue<Node *> q;
    q.push(root);
    while (!q.empty()) {
        Node *n = q.front();
        q.pop();
        if (n == NULL) continue;
        printf("%d ", n->val);
        q.push(n->left);
        q.push(n->right);
    }
    printf("\n");
}

int main() {
    Ring r;
    r.push(1);
    r.push(2);
    r.push(3);
    r.print();
    r.pop();
    r.print();
    Node *a = new Node(1);
    Node *b = new Node(2);
    Node *c = new Node(3);
    a->left = b;
    a->right = c;
    bfs(a);
    return 0;
}
