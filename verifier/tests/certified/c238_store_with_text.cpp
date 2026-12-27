// V94: a key-value store: text in the entries, and a request deletes under its own Scope
// V87b certifies it. Start here. Stored text is Str::keep'd and freed when it is replaced or deleted, and entries are reused, so
// memory stays flat.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
struct Entry {
    topstack::Str key;
    topstack::Str val;
    Entry* next = nullptr;
};
struct Slot {
    Entry* p = nullptr;
};

static unsigned hash_of(topstack::Str k) {
    unsigned h = 2166136261u;
    int n = static_cast<int>(k.size());
    for (int i = 0; i < n; i++) {
        if (i >= 0 && i < static_cast<int>(k.size())) {
            char c = k[i];
            int d = c;
            h = (h + static_cast<unsigned>(d & 255)) * 16777619u;
        }
    }
    return h;
}
static Entry* find(topstack::GrowBuf<Slot>& t, topstack::Str k) {
    if (t.size() == 0) {
        return nullptr;
    }
    unsigned h = hash_of(k);
    std::size_t i = static_cast<std::size_t>(h) % t.size();
    Entry* e = t[i].p;
    while (e != nullptr) {
        topstack::Str a = e->key;
        if (a == k) {
            return e;
        }
        e = e->next;
    }
    return nullptr;
}
static void set(topstack::GrowBuf<Slot>& t, Slot& next_entry, topstack::Str k, topstack::Str v) {
    if (t.size() == 0) {
        return;
    }
    Entry* old = find(t, k);
    topstack::Str kept_v = topstack::Str::keep(v);  // outlives the request's Scope
    if (old != nullptr) {
        topstack::Str w = old->val;
        w.free();
        old->val = kept_v;
        return;
    }
    unsigned h = hash_of(k);
    std::size_t i = static_cast<std::size_t>(h) % t.size();
    topstack::Str kept_k = topstack::Str::keep(k);
    Entry* first = t[i].p;
    Entry* e = next_entry.p;
    if (e != nullptr) {
        next_entry.p = nullptr;
        e->key = kept_k;
        e->val = kept_v;
        e->next = first;
        t[i].p = e;
    }
}
// Makes sure there is an entry to use. Called before a request's Scope opens: an entry made inside would end with the request.
static void entry_ready(Slot& next_entry) {
    if (next_entry.p == nullptr) {
        Entry* e = topstack::heap_new<Entry>(Entry{topstack::Str(), topstack::Str(), nullptr});
        next_entry.p = e;
    }
}
static bool del(topstack::GrowBuf<Slot>& t, topstack::Str k) {
    if (t.size() == 0) {
        return false;
    }
    unsigned h = hash_of(k);
    std::size_t i = static_cast<std::size_t>(h) % t.size();
    Entry* prev = nullptr;
    Entry* e = t[i].p;
    while (e != nullptr) {
        Entry* nx = e->next;
        topstack::Str a = e->key;
        if (a == k) {
            if (prev == nullptr) {
                t[i].p = nx;
            } else {
                prev->next = nx;
            }
            a.free();
            topstack::Str w = e->val;
            w.free();
            topstack::heap_delete(e);
            return true;
        }
        prev = e;
        e = nx;
    }
    return false;
}
static bool take_text(topstack::GrowBuf<std::uint8_t>& in, int at, int n, topstack::Str& out) {
    int size = static_cast<int>(in.size());
    if (at < 0 || n < 0 || at > size || n > size - at) {
        return false;
    }
    out = topstack::Str();
    for (int i = 0; i < n; i++) {
        int q = at + i;
        char c = static_cast<char>(in[q]);
        out += c;
    }
    return true;
}
// One request: 8 bytes, "op" and where in them its key and its value are. The numbers come from outside, so the proof is for all
// of them.
static void request(topstack::GrowBuf<Slot>& t, Slot& next_entry, topstack::GrowBuf<std::uint8_t>& in, int op, int at, int n) {
    topstack::Scope mine;  // the request's own text, freed at the end
    topstack::Str k;
    topstack::Str v;
    bool ok = take_text(in, at, n, k);
    bool ok2 = take_text(in, 0, 4, v);
    if (!ok || !ok2) {
        std::printf("bad request\n");
        return;
    }
    if (op == 0) {
        Entry* e = find(t, k);
        if (e == nullptr) {
            std::printf("nil\n");
            return;
        }
        topstack::Str w = e->val;
        w.write(stdout);
        std::printf("\n");
    } else {
        if (op == 1) {
            set(t, next_entry, k, v);
            std::printf("ok\n");
        } else {
            bool gone = del(t, k);
            if (gone) {
                std::printf("1\n");
            } else {
                std::printf("0\n");
            }
        }
    }
}
static int number() {
    int z = 0;
    {
        int z_ = z;
        if (std::scanf("%d", &z_) != 1) std::abort();
        z = z_;
    }
    return z;
}
void topstack_main() {
    topstack::Scope s;  // the store
    topstack::GrowBuf<Slot> t;
    Slot next_entry;
    for (int i = 0; i < 1024; i++) {
        if (!t.push(Slot{nullptr})) {
            return;
        }
    }
    topstack::GrowBuf<std::uint8_t> in;
    for (int i = 0; i < 8; i++) {
        if (!in.push(static_cast<std::uint8_t>(0))) {
            return;
        }
    }
    int left = number();
    while (left > 0) {
        for (int i = 0; i < 8; i++) {
            int b = number();
            if (i < static_cast<int>(in.size())) {
                in[i] = static_cast<std::uint8_t>(b & 255);
            }
        }
        int op = number();
        int at = number();
        int n = number();
        entry_ready(next_entry);
        request(t, next_entry, in, op, at, n);
        left = left - 1;
    }
}
int main() {
    topstack_main();
    return 0;
}
