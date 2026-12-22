// V66: classes that own an array: a heap made in the constructor and freed in the destructor with
// members defined outside the class, a class template, a matrix of vectors, vectors with a size.
#include <climits>
#include <iostream>
#include <numeric>
#include <utility>
#include <vector>

class MinHeap {
    int *data;
    int capacity;
    int size;

 public:
    explicit MinHeap(int cap) {
        size = 0;
        capacity = cap;
        data = new int[cap];
    }
    ~MinHeap() { delete[] data; }
    int parent(int i) { return (i - 1) / 2; }
    void insert(int v);
    int extract();
    void sift(int i);
};

void MinHeap::insert(int v) {
    if (size == capacity) {
        std::cout << "full\n";
        return;
    }
    int i = size++;
    data[i] = v;
    while (i != 0 && data[parent(i)] > data[i]) {
        std::swap(data[i], data[parent(i)]);
        i = parent(i);
    }
}

int MinHeap::extract() {
    if (size == 0) return INT_MAX;
    int top = data[0];
    data[0] = data[--size];
    sift(0);
    return top;
}

void MinHeap::sift(int i) {
    int l = 2 * i + 1, r = l + 1, least = i;
    if (l < size && data[l] < data[least]) least = l;
    if (r < size && data[r] < data[least]) least = r;
    if (least != i) {
        std::swap(data[i], data[least]);
        sift(least);
    }
}

template <typename T>
class Stack {
    std::vector<T> items;

 public:
    void push(T v) { items.push_back(v); }
    T pop() {
        if (items.empty()) return 0;               // the caller's doing, so its author tests it
        T v = items.back();
        items.pop_back();
        return v;
    }
    bool empty() const { return items.empty(); }
};

static std::vector<int> squares(int n) {
    std::vector<int> v(n);
    for (int i = 0; i < n; i++) v[i] = i * i;
    return v;
}

int main() {
    MinHeap h(5);
    for (int v : {7, 3, 9, 1, 4, 8}) h.insert(v);
    for (int i = 0; i < 6; i++) std::cout << h.extract() << " ";
    std::cout << "\n";

    Stack<int> s;
    for (int i = 0; i < 4; i++) s.push(i * 3);
    while (!s.empty()) std::cout << s.pop() << " ";
    std::cout << "\n";

    int n = 3;
    std::vector<std::vector<int>> m(n, std::vector<int>(n, 1));
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) m[i][j] += i * j;
    int trace = 0;
    for (int i = 0; i < n; i++) trace += m[i][i];
    std::vector<int> q = squares(6);
    int total = std::accumulate(q.begin(), q.end(), 0);
    std::cout << trace << " " << total << "\n";
    return 0;
}
