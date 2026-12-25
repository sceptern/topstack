// V78: node** parameters: some only read the head
#include <stdio.h>
#include <stdlib.h>
struct node { int data; struct node *next; };
int length(struct node **head) { int n = 0; struct node *t = *head; while (t != NULL) { n++; t = t->next; } return n; }
void push(struct node **head, int d) { struct node *n = (struct node *)malloc(sizeof(struct node)); n->data = d; n->next = *head; *head = n; }
void show(struct node **head) { printf("%d:", length(head)); for (struct node *t = *head; t; t = t->next) printf(" %d", t->data); printf("\n"); }
float mean(struct node **head) { if (length(head) == 0) return 0; float s = (*head)->data; for (struct node *t = (*head)->next; t; t = t->next) s += t->data; return s / length(head); }
void reverse(struct node **head) { struct node *p = NULL, *c = *head, *n; while (c) { n = c->next; c->next = p; p = c; c = n; } *head = p; }
int main(void) { struct node *h = NULL; push(&h, 3); push(&h, 5); push(&h, 10); show(&h); reverse(&h); show(&h); printf("%.2f\n", mean(&h)); return 0; }
