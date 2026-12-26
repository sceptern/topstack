#include <stdio.h>
#include <stdlib.h>
typedef struct Stack { int cap; int top; int *data; } Stack;
Stack *make_stack(int cap) {
    Stack *s = (Stack *)malloc(sizeof(Stack));
    s->cap = cap; s->top = -1; s->data = (int *)malloc(sizeof(int) * cap);
    return s;
}
void grow(Stack *s) {
    int n = 2 * s->cap;
    int *t = (int *)malloc(sizeof(int) * n);
    for (int i = 0; i < s->top + 1; i++) t[i] = s->data[i];
    free(s->data);
    s->data = t;
    s->cap = n;
}
void push(Stack *s, int v) { if (s->top == s->cap - 1) grow(s); s->top++; s->data[s->top] = v; }
int pop(Stack *s) { int v = s->data[s->top]; s->top--; return v; }
int main() {
    Stack *s = make_stack(2);
    for (int i = 0; i < 10; i++) push(s, i * i);
    while (s->top >= 0) printf("%d ", pop(s));
    printf("%d\n", s->cap);
    free(s->data); free(s);
    return 0;
}
