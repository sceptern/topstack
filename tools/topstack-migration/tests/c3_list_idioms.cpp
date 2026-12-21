// V62: the usual list idioms: a node with a constructor, a dummy head on the stack, a helper in
// a namespace, a pointer passed by reference, and a main that reads its arguments.
#include <cstdio>
#include <cstdlib>

struct ListNode {
    int val;
    ListNode *next;
    ListNode(int x) : val(x), next(NULL) {}
};

namespace lists {
ListNode *partition(ListNode *head, int x) {
    ListNode fake(0);
    fake.next = head;
    ListNode *tail = &fake;
    ListNode *big = NULL;
    ListNode *bigTail = NULL;
    for (ListNode *p = head; p != NULL; p = p->next) {
        if (p->val >= x) {
            if (bigTail == NULL) { big = p; } else { bigTail->next = p; }
            bigTail = p;
            continue;
        }
        tail->next = p;
        tail = p;
    }
    if (bigTail != NULL) bigTail->next = NULL;
    tail->next = big;
    return fake.next;
}
}  // namespace lists

static void dropFirst(ListNode *&head) {
    if (head == NULL) return;
    head = head->next;
}

static void printList(ListNode *h) {
    while (h != NULL) {
        int v = h->val;
        printf("%d ", v);
        h = h->next;
    }
    printf("\n");
}

int main(int argc, char **argv) {
    int x = 3;
    if (argc > 1) x = atoi(argv[1]);
    int a[6] = {5, 1, 4, 2, 6, 3};
    ListNode *head = NULL;
    ListNode *p = NULL;
    for (int i = 0; i < 6; i++) {
        ListNode *q = new ListNode(a[i]);
        if (head == NULL) { head = q; p = q; } else { p->next = q; p = q; }
    }
    printList(head);
    ListNode *r = lists::partition(head, x);
    printList(r);
    dropFirst(r);
    printList(r);
    return 0;
}
