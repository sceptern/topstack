// V21: modern C++ in certified code. A small inventory: items in a GrowBuf, walked with a
// range for; a lambda that counts; a function pointer picking a pricing rule; a template
// for the larger of two values; a constant global; and an event log edited in place.
#include <cstdio>
#include <utility>
#include <topstack/grow_buf.hpp>
#include <topstack/records.hpp>

namespace {
constexpr int MAX_STOCK = 50;
static int audits = 0;

struct Sale { int item = 0; int qty = 0; };
struct Restock { int item = 0; int qty = 0; };

template <class T> static T larger(T a, T b) {
    if (a < b) return b;
    return a;
}
static int list_price(int base) { return base; }
static int sale_price(int base) { return base - base / 4; }
static auto make_tax(int pct) { return [pct](int x) -> int { return x + x * pct / 100; }; }

static int depth_of(int n) {
    if (n <= 1) return 0;
    return depth_of(n / 2) + 1;
}

struct Shelf {
    int checked = 0;
    topstack::GrowBuf<int> marks;
    bool scan_even(int i) {
        if (i <= 0) return true;
        checked = checked + 1;
        bool r = scan_odd(i - 1);
        return r;
    }
    bool scan_odd(int i) {
        if (i <= 0) return false;
        checked = checked + 1;
        bool r = scan_even(i - 1);
        return r;
    }
};
}

void modern_demo(int n, bool on_sale) {
    topstack::GrowBuf<int> stock;
    for (int i = 0; i < n; i++) {
        if (!stock.push(larger(i * 7 % MAX_STOCK, 3))) return;
    }
    topstack::GrowBuf<int> shelf = std::move(stock);
    int total = 0;
    int low = 0;
    auto count_low = [&low](int q) {
        if (q < 10) low = low + 1;
    };
    for (const int& q : shelf) {
        total = total + q;
        count_low(q);
    }
    int (*price)(int) = on_sale ? &sale_price : &list_price;
    auto tax = make_tax(8);
    int& sum = total;
    int p = price(sum);
    sum = tax(p);
    topstack::RecordBuf<Sale, Restock> log;
    for (int i = 0; i < n; i++) {
        log.push(Sale{i % 5, 1 + i % 3});
        if (i % 4 == 0) log.push(Restock{i % 5, 10});
    }
    log.edit(topstack::overload{
        [&](Sale& s) { s.qty = s.qty * 2; },
        [&](Restock& r) { r.qty = r.qty + 1; },
    });
    int sold = 0;
    log.for_each(topstack::overload{
        [&](const Sale& s) { sold = sold + s.qty; },
        [&](const auto&) {},
    });
    audits = audits + 1;
    Shelf sh;
    bool even = sh.scan_even(n % 20);
    int checked = sh.checked;
    int d = depth_of(n);
    int ev = 0;
    if (even) ev = 1;
    int a = audits;
    std::printf("modern_demo: total %d, low %d, sold %d, depth %d, even %d, checked %d, audits %d\n",
                total, low, sold, d, ev, checked, a);
}
