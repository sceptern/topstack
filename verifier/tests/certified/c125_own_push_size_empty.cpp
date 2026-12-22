// V66: a class of the program's own with methods named as a buffer's: push, size, empty, clear
#include <cstdio>
#include <topstack/grow_buf.hpp>
namespace {
struct Stack {
    topstack::GrowBuf<int> items;
    bool push(int v) {
        if (!items.push(v)) return false;
        return true;
    }
    int pop() {
        int k = static_cast<int>(items.size()) - 1;
        if (k < 0) return 0;
        int v = items[k];
        items.truncate(items.size() - 1);
        return v;
    }
    int size() { return static_cast<int>(items.size()); }
    bool empty() { return items.size() == 0; }
    void clear() { items.clear(); }
};
}
void stack_demo(int n) {
    Stack s;
    for (int i = 0; i < n; ++i) {
        if (!s.push(i * i)) return;
    }
    int had = s.size();
    int top = s.pop();
    int next = s.pop();
    s.clear();
    bool none = s.empty();
    std::printf("%d %d %d %d\n", had, top, next, none ? 1 : 0);
}
int main() { stack_demo(5); }
