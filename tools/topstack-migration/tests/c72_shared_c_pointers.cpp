// V95: the same in C, with node**
#include <stdio.h>
#include <stdlib.h>
struct node { int v; struct node* next; };
static int build(struct node** head, struct node** tail, int n) {
    if (n == 0) return 0;
    struct node* x = (struct node*)malloc(sizeof(struct node));
    x->v = n; x->next = NULL;
    if (*head == NULL) *head = x; else (*tail)->next = x;
    *tail = x;
    return 1 + build(head, tail, n - 1);
}
int main(void) {
    struct node* h = NULL; struct node* t = NULL;
    int c = build(&h, &t, 5);
    printf("%d\n", c);
    for (struct node* p = h; p != NULL; p = p->next) printf("%d ", p->v);
    printf("%d\n", t->v);
    return 0;
}
