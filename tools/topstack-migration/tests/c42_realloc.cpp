// V78: a C struct whose array grows with realloc
#include <stdio.h>
#include <stdlib.h>
typedef struct { int *data; int size; int capacity; } Vec;
void init(Vec *v) { v->size = 0; v->capacity = 2; v->data = (int *)malloc(v->capacity * sizeof(int)); }
void push(Vec *v, int x) { if (v->size == v->capacity) { v->capacity *= 2; v->data = (int *)realloc(v->data, v->capacity * sizeof(int)); } v->data[v->size++] = x; }
int get(Vec *v, int i) { if (i < 0 || i >= v->size) { printf("bad index\n"); exit(1); } return v->data[i]; }
int main(void) { Vec v; init(&v); for (int i = 0; i < 10; i++) push(&v, i * i); int s = 0; for (int i = 0; i < v.size; i++) s += get(&v, i); printf("%d %d\n", s, v.size); free(v.data); return 0; }
