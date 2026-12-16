#include <topstack/grow_buf.hpp>

// V26: a global object whose struct has a constructor and a destructor. Both run outside
// main (before it, and after it returns), so they only do scalar work on the object's
// fields. Each root still starts from any state earlier calls can leave.
namespace {
struct Log {
    int count = 0;
    int limit = 0;
    int dropped = 0;
    topstack::GrowBuf<int> items;
    Log() {
        count = 1;
        limit = 64;
    }
    ~Log() {
        if (dropped > 0) {
            count = count - dropped;
        }
        dropped = 0;
    }
    bool add(int v) {
        if (count >= limit) {
            dropped = dropped + 1;
            return true;
        }
        if (!items.push(v)) return false;
        count = count + 1;
        return true;
    }
};
}
static Log log_;

void note(int v) {
    if (!log_.add(v)) return;
    if (!log_.add(v + 1)) return;
    int last = 0;
    int k = static_cast<int>(log_.items.size()) - 1;
    if (k >= 0 && k < log_.items.size()) last = log_.items[k];
    log_.count = log_.count + last % 2;
}
