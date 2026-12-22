// V68: topstack::SlotArray as a field, a local and a parameter, with every operation the
// verifier reads. No access has a test of its own.
#include <cstdio>
#include <topstack/slot_array.hpp>
namespace {
struct Entry {
    int key = 0;
    long long value = 0;
};

struct Table {
    topstack::SlotArray<Entry> slots;
    bool grow(std::size_t n) {
        if (!slots.resize(n))
            return false;
        return true;
    }
    int find(int key) {
        const std::size_t n = slots.size();
        if (n == 0)
            return -1;
        std::size_t i = static_cast<unsigned>(key) % n;
        for (int left = 0; left < 1000; ++left) {
            if (!slots.has(i))
                return static_cast<int>(i);
            if (slots.get(i).key == key)
                return static_cast<int>(i);
            i = i + 1;
            if (i >= n) {
                i = 0;
            }
        }
        return -1;
    }
    bool add(int key, long long by) {
        const int at = find(key);
        if (at < 0)
            return false;
        if (slots.has(at)) {
            slots.get(at).value = slots.get(at).value + by;
        } else {
            slots.emplace(at, Entry{key, by});
        }
        return true;
    }
    long long value_of(int key) {
        const int at = find(key);
        if (at < 0)
            return 0;
        if (!slots.has(at))
            return 0;
        const long long v = slots.get(at).value;
        return v;
    }
};

bool squares(topstack::SlotArray<int> &s, int n) {
    if (!s.resize(n))
        return false;
    for (int i = 0; i < n; i++) {
        if (i % 3 != 0) {
            s.emplace(i, i * i);
        }
    }
    return true;
}
int total(topstack::SlotArray<int> &s) {
    int t = 0;
    const int n = static_cast<int>(s.size());
    for (int i = 0; i < n; ++i) {
        if (s.has(i) && s.get(i) > 1) {
            t = t + s.get(i);
        }
    }
    return t;
}
} // namespace

void run(int n) {
    Table t;
    if (!t.grow(64))
        return;
    for (int i = 0; i < n; i++) {
        if (!t.add((i * 7) % 11, i))
            return;
    }
    const int r1 = static_cast<int>(t.slots.count());
    const long long r2 = t.value_of(3);
    std::printf("%d %lld\n", r1, r2);

    topstack::SlotArray<int> s;
    if (!squares(s, 20))
        return;
    const int r3 = static_cast<int>(s.count());
    const int r4 = total(s);
    std::printf("%d %d\n", r3, r4);
    s.erase(4);
    s.get(5) = 100;
    s.set_mark(7, 9);
    const int r5 = static_cast<int>(s.count());
    const int r6 = total(s);
    const int r7 = static_cast<int>(s.mark(7));
    std::printf("%d %d %d\n", r5, r6, r7);
    s.truncate(8);
    const int r8 = static_cast<int>(s.count());
    const int r9 = static_cast<int>(s.size());
    std::printf("%d %d\n", r8, r9);
    s.clear();
    s.emplace(0);
    const int r10 = static_cast<int>(s.count());
    const int r11 = s.get(0);
    std::printf("%d %d\n", r10, r11);
}
int main() { run(100); }
