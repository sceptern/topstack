// V78: pointers to links: a search for the end of a list, a tail pointer, a tree's cursor
#include <stdio.h>
#include <stdlib.h>
struct Node { int key; struct Node *next; };
struct Tree { int key; struct Tree *left; struct Tree *right; };
void append(struct Node **head, int key) {
    struct Node **p = head;
    while (*p) p = &(*p)->next;
    *p = (struct Node *)malloc(sizeof(struct Node));
    (*p)->key = key; (*p)->next = NULL;
}
void insert_sorted(struct Node **head, int key) {
    struct Node **p = head;
    while (*p && (*p)->key < key) p = &(*p)->next;
    struct Node *n = (struct Node *)malloc(sizeof(struct Node));
    n->key = key; n->next = *p;
    *p = n;
}
void remove_key(struct Node **head, int key) {
    for (struct Node **p = head; *p; p = &(*p)->next) {
        if ((*p)->key == key) { *p = (*p)->next; return; }
    }
}
struct Node *range(int n) {
    struct Node *head = NULL, **tail = &head;
    for (int i = 0; i < n; i++) {
        struct Node *x = (struct Node *)malloc(sizeof(struct Node));
        x->key = i * 10; x->next = NULL;
        *tail = x; tail = &x->next;
    }
    return head;
}
void put(struct Tree **root, int key) {
    struct Tree **p = root;
    while (*p) {
        if ((*p)->key == key) return;
        p = key < (*p)->key ? &(*p)->left : &(*p)->right;
    }
    struct Tree *t = (struct Tree *)malloc(sizeof(struct Tree));
    t->key = key; t->left = NULL; t->right = NULL;
    *p = t;
}
void show(struct Node *n) { while (n) { printf("%d ", n->key); n = n->next; } printf("\n"); }
void walk(struct Tree *t) { if (!t) return; walk(t->left); printf("%d ", t->key); walk(t->right); }
int main(void) {
    struct Node *h = NULL;
    append(&h, 5); append(&h, 9); insert_sorted(&h, 7); insert_sorted(&h, 1); insert_sorted(&h, 12); show(h);
    remove_key(&h, 1); remove_key(&h, 9); remove_key(&h, 100); show(h);
    struct Node *r = range(6); show(r);
    struct Tree *t = NULL; int k[7] = {5, 2, 8, 1, 9, 2, 6};
    for (int i = 0; i < 7; i++) put(&t, k[i]);
    walk(t); printf("\n");
    return 0;
}
