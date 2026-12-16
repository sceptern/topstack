#include <cstddef>
#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// The hole found in V11 (present since V7): Goose folds 65536 * 65536 exactly (2^32),
// C++ computes it in int and wraps to 0 (-fwrapv). The V10 mirror printed the constants
// bare, Goose took the branch for dead and accepted the out-of-bounds index; C++ runs it.
// The mirror now gives arithmetic on constants its C++ type, and Goose rejects the index.
void root() {
    topstack::GrowBuf<int> b;
    if (!b.push(1)) return;
    if (65536 * 65536 == 0) {
        b[5] = 7;
    }
}
