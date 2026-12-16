#include <topstack/grow_buf.hpp>

// V26: a global object's destructor may not divide: it runs after main returns, and a
// division by zero there would be undefined behavior the model's quiet check excludes.
namespace {
struct Stats {
    int total = 0;
    int runs = 0;
    int mean = 0;
    topstack::GrowBuf<int> seen;
    ~Stats() {
        mean = total / runs;
    }
};
}
static Stats stats_;

void run(int v) {
    stats_.total = stats_.total + v;
    stats_.runs = stats_.runs + 1;
    if (!stats_.seen.push(v)) return;
}
