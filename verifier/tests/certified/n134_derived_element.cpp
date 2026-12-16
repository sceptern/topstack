#include <topstack/grow_buf.hpp>

// V26: a derived struct is no element of TopStack memory: its C++ layout is not its fields
// in order (the base's tail padding), so only objects of it are certified.
struct P {
    long long a = 0;
    char c = 'x';
};
struct Q : P {
    char d = 'y';
};

void run(int n) {
    topstack::GrowBuf<Q> qs;
    for (int i = 0; i < n; i++) {
        if (!qs.push(Q{})) return;
    }
}
