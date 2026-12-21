#include <cstdio>

struct ListNode {
    int val;
    ListNode *next;
};

static int sum(int a[], int n) {
    int s = 0;
    for (int i = 0; i < n; i++) s = s + a[i];
    return s;
}

static ListNode* createList(int a[], int n) {
    ListNode *head = NULL, *p = NULL;
    for (int i = 0; i < n; i++) {
        ListNode* q = new ListNode;
        q->val = a[i];
        q->next = NULL;
        if (head == NULL) { head = q; p = q; } else { p->next = q; p = q; }
    }
    return head;
}

static void letters(const char d[], const int f[], int n) {
    for (int i = 0; i < n; i++) printf("%c%d", d[i], f[i]);
    printf("\n");
}

int main(int argc, char** argv) {
    char ls[] = {'a', 'b', 'c'};
    int fs[] = {5, 9, 12};
    letters(ls, fs, sizeof(ls) / sizeof(ls[0]));
    int a[] = {1, 2, 3, 4, 5};
    int b[] = {7, 8};
    ListNode* h = createList(a, sizeof(a) / sizeof(a[0]));
    int t = 0;
    for (ListNode* p = h; p != NULL; p = p->next) t = t + p->val;
    printf("%d %d %d\n", t, sum(a, 5), sum(b, sizeof(b)/sizeof(int)));
    return 0;
}
