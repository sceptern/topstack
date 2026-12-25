// V78: a C struct that owns a malloc'd array, swaps through pointers and calls itself with it
#include <stdio.h>
#include <stdlib.h>
struct MinHeap { int *harr; int capacity; int heap_size; };
void swap(int *x, int *y) { int t = *x; *x = *y; *y = t; }
struct MinHeap *create(int cap) { struct MinHeap *h = (struct MinHeap *)malloc(sizeof(struct MinHeap)); h->heap_size = 0; h->capacity = cap; h->harr = (int *)malloc(cap * sizeof(int)); return h; }
void insertKey(struct MinHeap *h, int k) { if (h->heap_size == h->capacity) { printf("overflow\n"); return; } h->heap_size++; int i = h->heap_size - 1; h->harr[i] = k; while (i != 0 && h->harr[(i - 1) / 2] > h->harr[i]) { swap(&h->harr[i], &h->harr[(i - 1) / 2]); i = (i - 1) / 2; } }
void heapify(struct MinHeap *h, int i) { int l = 2 * i + 1, r = 2 * i + 2, s = i; if (l < h->heap_size && h->harr[l] < h->harr[i]) s = l; if (r < h->heap_size && h->harr[r] < h->harr[s]) s = r; if (s != i) { swap(&h->harr[i], &h->harr[s]); heapify(h, s); } }
int extractMin(struct MinHeap *h) { if (h->heap_size <= 0) return -1; if (h->heap_size == 1) { h->heap_size--; return h->harr[0]; } int root = h->harr[0]; h->harr[0] = h->harr[h->heap_size - 1]; h->heap_size--; heapify(h, 0); return root; }
int main() { struct MinHeap *h = create(11); insertKey(h, 3); insertKey(h, 2); insertKey(h, 15); insertKey(h, 5); insertKey(h, 4); insertKey(h, 45); printf("%d ", extractMin(h)); printf("%d ", extractMin(h)); printf("%d\n", h->harr[0]); free(h->harr); free(h); }
