// V75: one heap object handed about by pointer, with an array in it, in C's style.
#include <cstdio>
#include <cstdlib>
struct Stack { int top; int cap; int* items; };
Stack* createStack(int cap) {
    Stack* s = (Stack*)malloc(sizeof(Stack));
    if (s == NULL) return NULL;
    s->top = -1;
    s->cap = cap;
    s->items = (int*)malloc(cap * sizeof(int));
    if (!s->items) { free(s); return NULL; }
    return s;
}
bool isFull(const Stack* s) { return s->top == s->cap - 1; }
bool isEmpty(Stack* s) { return s->top == -1; }
void push(Stack* s, int x) {
    if (isFull(s)) return;
    s->top++;
    if (s->top < 0 || s->top >= s->cap) return;
    s->items[s->top] = x;
}
int pop(Stack* s) {
    if (isEmpty(s) || s->top < 0 || s->top >= s->cap) return -1;
    int x = s->items[s->top];
    s->top--;
    return x;
}
void destroy(Stack* s) { if (s) { free(s->items); free(s); } }
int main() {
    Stack* s = createStack(5);
    if (!s) { printf("no memory\n"); return 1; }
    for (int i = 0; i < 8; i++) push(s, i * i);
    printf("%d\n", pop(s));
    while (!isEmpty(s)) { int v = pop(s); printf("%d ", v); }
    printf("\n");
    destroy(s);
    return 0;
}
