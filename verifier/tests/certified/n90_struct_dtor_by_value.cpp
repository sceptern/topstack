#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
// A struct with a destructor cannot be returned or copied by value (only memberwise copies).
struct Handle {
    int id = 0;
    ~Handle() {
        id = 0;
    }
};
Handle make_handle(int n) {
    Handle h;
    h.id = n;
    return h;
}
void run(int n) {
    topstack::GrowBuf<int> b;
    Handle h = make_handle(n);
    if (!b.push(h.id)) return;
}
