#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// break, continue and ||. A break leaves the loop after running the destructors of the
// objects declared in its body; the model and the mirror both do the same.
namespace {
struct Guard {
    int depth = 0;
    topstack::GrowBuf<int> trail;
    Guard(int d) {
        depth = d;
    }
    ~Guard() {
        depth = 0;
        trail.clear();
    }
};
}

void scan(int n, int stop) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i++) {
        if (!b.push(i)) return;
    }
    int found = -1;
    int skipped = 0;
    for (int i = 0; i < n; i++) {
        Guard g(i);
        if (i % 3 == 0 || i == 1) {
            skipped = skipped + 1;
            continue;
        }
        if (i < b.size() && b[i] == stop) {
            found = i;
            break;
        }
    }
    int w = 0;
    while (w < 100) {
        w = w + 1;
        if (w > n || w > stop) {
            break;
        }
    }
}
