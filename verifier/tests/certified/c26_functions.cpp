#include <cstdint>
#include <iostream>
#include <topstack/grow_buf.hpp>
#include <topstack/stack.hpp>

// V14: functions. Early returns anywhere (value, void, pointer and bool functions),
// bool predicates, division inside `if (d > 0)`, and structs passed, returned and
// copied by value.

static int find(topstack::GrowBuf<int>& b, int x) {
    for (int i = 0; i < 1000; i++) {
        if (!(i < b.size())) return -1;
        if (b[i] == x) return i;
    }
    return -1;
}

static int fib(int n) {
    if (n < 2) return n;
    int a = fib(n - 1);
    int c = fib(n - 2);
    return a + c;
}

static int* first_positive(topstack::GrowBuf<int>& b) {
    for (int i = 0; i < 100; i++) {
        if (i < b.size() && b[i] > 0) {
            int* q = &b[i];
            return q;
        }
    }
    return nullptr;
}

static void clamp_all(topstack::GrowBuf<int>& b, int hi) {
    if (hi < 0) return;
    for (int i = 0; i < 100; i++) {
        if (i < b.size()) {
            if (b[i] > hi) b[i] = hi;
        }
    }
}

static bool fill(topstack::GrowBuf<int>& b, int n) {
    if (n <= 0) return true;
    for (int i = 0; i < n; i++) {
        if (!b.push(i * 3 - 7)) return false;
    }
    return true;
}

void run_returns(int n, int x) {
    topstack::GrowBuf<int> b;
    if (!fill(b, n % 50)) return;
    int at = find(b, x);
    clamp_all(b, 20);
    int f = fib(n % 15);
    int* p = first_positive(b);
    int v = 0;
    if (p != nullptr) v = *p;
    std::cout << at << " " << f << " " << v << "\n";
}

static bool is_prime(int n) {
    if (n < 2) return false;
    for (int d = 0; d < 1000; d++) {
        if (d < 2) continue;
        if (d * d > n) return true;
        if (d > 0) {
            if (n % d == 0) return false;
        }
    }
    return true;
}

static bool even(int n) {
    return n % 2 == 0;
}

namespace {
struct Counter {
    int hits = 0;
    bool busy() {
        return hits > 3;
    }
    void hit() {
        hits = hits + 1;
    }
};
}

static bool collect(topstack::GrowBuf<int>& out, int n) {
    for (int i = 0; i < n; i++) {
        bool p = is_prime(i);
        bool e = even(i);
        if (p && !e) {
            if (!out.push(i)) return false;
        }
    }
    return true;
}

void run_predicates(int n) {
    topstack::GrowBuf<int> primes;
    if (!collect(primes, n % 200)) return;
    Counter c;
    for (int i = 0; i < 10; i++) {
        bool b = c.busy();
        if (!b) c.hit();
    }
    bool last = even(n);
    std::size_t count = primes.size();
    std::cout << count << " " << last << "\n";
}

struct Vec2 {
    double x = 0.0;
    double y = 0.0;
};

struct Body {
    Vec2 pos;
    Vec2 vel;
    int id = 0;
};

static Vec2 add(Vec2 a, Vec2 b) {
    Vec2 r{a.x + b.x, a.y + b.y};
    return r;
}

static Vec2 scale(Vec2 v, double k) {
    if (k == 1.0) return v;
    Vec2 r{v.x * k, v.y * k};
    return r;
}

static Body step(Body b, double dt) {
    Vec2 d = scale(b.vel, dt);
    b.pos = add(b.pos, d);
    return b;
}

void simulate(int n) {
    topstack::GrowBuf<double> xs;
    Body b;
    b.vel.x = 1.0;
    b.vel.y = 0.5;
    b.id = 7;
    Body start = b;
    int steps = n % 100;
    for (int i = 0; i < steps; i++) {
        b = step(b, 0.1);
        if (!xs.push(b.pos.x)) return;
    }
    Vec2 far = b.pos;
    double fx = far.x;
    double sx = start.pos.x;
    std::cout << fx << " " << sx << "\n";
}
