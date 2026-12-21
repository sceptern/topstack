#include <memory>
#include <new>
#define MAKE(T) new T()
struct N { int v; N* next; N(int a, N* b) : v(a), next(b) {} };
struct P { int x = 0, y = 0; };
template <class T> T* mk() { return new T; }
int f() {
    int* a = new int[4];
    delete[] a;
    alignas(int) unsigned char buf[sizeof(int)];
    int* pl = new (buf) int(3);
    std::unique_ptr<int> u(new int(5));
    u.reset(new int(6));
    auto* q = new auto(7);
    delete q;
    int* m = MAKE(int);
    delete m;
    N* list = new N(1, new N(2, nullptr));
    int s = list->v + list->next->v + *pl + *u;
    delete list->next;
    delete list;
    P* p = new P{1, 2};
    P* z = new P;
    s += p->x + z->y + (*mk<int>() = 0);
    delete p; ::delete z;
    return s;
}
int main() { return f() - 13; }
