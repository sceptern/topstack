#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

// Ordinary spellings that mean the same as the canonical ones: braceless bodies,
// compound assignment, ++, extra parentheses, this->, `if (p)`, `p == nullptr`,
// `auto`, `const`, brace initialization, `class` with access specifiers, and a
// trailing `return;`.
namespace {
class Counter {
public:
    int hits{0};
    topstack::GrowBuf<int> seen;
    bool hit(int v) {
        if (!this->seen.push(v)) return false;
        this->hits += 1;
        return true;
    }
};
}

void spellings(int n) {
    topstack::GrowBuf<int> b;
    for (int i = 0; i < n; i += 1)
        if (!b.push((i * 3))) return;
    const int last = n - 1;
    auto total = 0;
    int k{0};
    while (k < n) {
        if ((k) >= 0 && k < b.size()) total += b[(k)];
        ++k;
    }
    int* p = nullptr;
    if (last >= 0 && last < b.size()) {
        int* q = &b[last];
        p = q;
    }
    if (p) *p = total;
    if (p == nullptr) total -= 1;
    Counter c;
    if (!c.hit(total)) return;
    return;
}

// Ordinary C++ next to TopStack code. The ordinary statements inside a certified
// function are islands: they may compute ints for the TopStack code and read its ints,
// but not touch its memory. Ordinary functions and classes sit in the same file.
struct Stats {
    std::vector<int> samples;
    std::string label = "stats";
    int largest() const { return samples.empty() ? 0 : *std::max_element(samples.begin(), samples.end()); }
};

static int clamp_to(int x, int hi) {
    int r = x;
    if (r > hi) {
        r = hi;
    }
    if (r < 0) {
        r = 0;
    }
    return r;
}

void histogram(int n) {
    std::vector<int> input;
    for (int i = 0; i < n; ++i) input.push_back((i * 7) % 10);
    int count = static_cast<int>(input.size());
    topstack::GrowBuf<int> bins;
    for (int b = 0; b < 10; b++) {
        if (!bins.push(0)) return;
    }
    for (int i = 0; i < count; i++) {
        int v = input[i];
        int slot = clamp_to(v, 9);
        if (slot >= 0 && slot < bins.size()) {
            bins[slot] = bins[slot] + 1;
        }
    }
    int peak = 0;
    for (int b = 0; b < 10; b++) {
        if (b < bins.size()) {
            int here = bins[b];
            std::cout << "bin " << b << ": " << here << "\n";
            if (here > peak) {
                peak = here;
            }
        }
    }
    Stats s;
    s.samples = input;
    int largest = s.largest();
    std::cout << s.label << " peak " << peak << " largest " << largest << "\n";
}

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

// Calls inside expressions, to pure functions: by-value int/char parameters, an int or
// char result, no while loops and no ordinary code. Such a call can be hoisted before its
// statement without changing what the statement does.
static int sq(int x) {
    return x * x;
}

static int clamp3(int x, int lo, int hi) {
    int r = x;
    if (r < lo) {
        r = lo;
    }
    if (r > hi) {
        r = hi;
    }
    return r;
}

static char digit(int d) {
    const char digits[] = "0123456789";
    char c = 'x';
    for (int k = 0; k < 10; k++) {
        if (k == d && k < sizeof(digits)) {
            c = digits[k];
        }
    }
    return c;
}

static int sum_sq(int a, int b) {
    return sq(a) + sq(b);
}

void calls(int n) {
    topstack::GrowBuf<int> b;
    topstack::GrowBuf<char> text;
    for (int i = 0; i < n; i++) {
        if (!b.push(sq(i) + 1)) return;
        if (!text.push(digit(clamp3(i, 0, 9)))) return;
    }
    int j = clamp3(n - 1, 0, 1000);
    if (sq(2) > 3 && j < b.size()) {
        b[j] = sum_sq(j, 2);
    }
    int k = clamp3(sq(n), 0, 50) / 2;
}
