// V78: a function that makes one node and then more: a Scope of its own would free what it stores in the caller's table
#include <cstdio>
#include <cstdlib>
struct node { double* value; node* next; int n; };
node** make_table(int n) { return (node**)malloc(n * sizeof(node*)); }
void fill_table(node** table, double* values, int size) {
    node *cur = nullptr, *prev;
    prev = (node*)malloc(sizeof(node));
    table[0] = prev; *values = 0.5; prev->value = values++; prev->n = 0;
    for (int i = 1; i < size; i++) { cur = (node*)malloc(sizeof(node)); *values = i; cur->value = values++; cur->n = i * size; table[i] = cur; prev->next = cur; prev = cur; }
    cur->next = nullptr;
}
node** build(double** v, int n) { *v = (double*)malloc(n * sizeof(double)); node** t = make_table(n); fill_table(t, *v, n); return t; }
int main() {
    double* v; node** t = build(&v, 10); node** t2 = build(&v, 7); int s = 0;
    for (node* p = t[0]; p; p = p->next) s += p->n;
    for (node* p = t2[0]; p; p = p->next) s += p->n + (int)*p->value;
    printf("%d\n", s); return 0;
}
