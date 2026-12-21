#pragma once
#include <topstack/grow_buf.hpp>

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string_view>
#include <type_traits>

namespace topstack {

namespace detail {

template <class K>
inline constexpr bool is_text_key = std::is_convertible_v<const K&, std::string_view> && !std::is_pointer_v<K> && !std::is_array_v<K>;

inline std::uint64_t load64(const unsigned char* p) { std::uint64_t v; std::memcpy(&v, p, 8); return v; }
inline std::uint64_t load32(const unsigned char* p) { std::uint32_t v; std::memcpy(&v, p, 4); return v; }

inline std::uint64_t hash_bytes(const unsigned char* s, std::size_t n) {
    const std::uint64_t K = 11400714819323198485ull;
    std::uint64_t h = static_cast<std::uint64_t>(n) * K, w = 0;
    if (n > 8) {
        std::size_t i = 0;
        while (i < n - 8) {
            h = (h ^ load64(s + i)) * K;
            h = (h << 29) | (h >> 35);
            i += 8;
        }
        w = load64(s + n - 8);
    } else if (n >= 4) {
        w = load32(s) | load32(s + n - 4) << 32;
    } else if (n > 0) {
        w = s[0] | static_cast<std::uint64_t>(s[n >> 1]) << 8 | static_cast<std::uint64_t>(s[n - 1]) << 16;
    }
    h = (h ^ w) * K;
    h = (h ^ (h >> 32)) * 15485907386658061715ull;
    return h ^ (h >> 32);
}
} // namespace detail

// Hashes for HashMap. Integers, enums and pointers are mixed directly; text keys
// (std::string_view, topstack::Text) hash their characters; other types whose bytes fully
// determine their value (no padding, no floats: std::has_unique_object_representations)
// are hashed byte by byte. Anything else needs a hash of its own, passed as HashMap's
// third template argument.
template <class K>
struct Hash {
    std::uint64_t operator()(const K& k) const {
        if constexpr (detail::is_text_key<K>) {
            std::string_view v = k;
            return detail::hash_bytes(reinterpret_cast<const unsigned char*>(v.data()), v.size());
        } else if constexpr (std::is_integral_v<K> || std::is_enum_v<K> || std::is_pointer_v<K>) {
            std::uint64_t x;
            if constexpr (std::is_pointer_v<K>) {
                x = static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(k));
            } else {
                x = static_cast<std::uint64_t>(k);
            }
            return mix(x);
        } else {
            static_assert(std::has_unique_object_representations_v<K>,
                          "topstack::Hash<K> hashes K's bytes, so K must not have padding or "
                          "floating-point fields; pass a hash of your own as HashMap's third "
                          "template argument");
            unsigned char bytes[sizeof(K)];
            std::memcpy(bytes, &k, sizeof(K));
            std::uint64_t h = 0xcbf29ce484222325ull;
            for (unsigned char b : bytes) {
                h = (h ^ b) * 0x100000001b3ull;
            }
            return mix(h);
        }
    }

    static std::uint64_t mix(std::uint64_t z) {
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ull;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebull;
        return z ^ (z >> 31);
    }
};

// Key equality for HashMap: text keys compare their characters, others use ==.
template <class K>
struct KeyEq {
    bool operator()(const K& a, const K& b) const {
        if constexpr (detail::is_text_key<K>) {
            return std::string_view(a) == std::string_view(b);
        } else {
            return a == b;
        }
    }
};

// An open-addressing hash map in TopStack memory.
//
// Layout: one byte of control per slot (empty, deleted, or 7 bits of the key's hash) and,
// separately, the slots themselves, each holding a key and its value together. A lookup
// walks the dense control bytes and only reads a slot whose 7 bits match, so a miss rarely
// touches slot memory at all.
//
// Lookups give an index instead of an iterator or pointer:
//
//     int i = m.find(key);              // like m.find(key), or -1 when absent
//     if (m.found(i)) m.value(i) += 1;  // like it != m.end(), it->second
//
// An index stays inside the map's memory whatever happens to the map: after put, remove
// or growth it may name another entry (or none, which value() catches), but it never
// points outside the table.
//
// Keys and values are copied when the table grows, so both must be trivially copyable
// (scalars and plain structs). String keys are views (std::string_view or topstack::Text):
// the map does not copy the characters, so they must stay alive while the map uses them,
// for example in a GrowBuf that outlives it. The two arrays each grow on a stack of their
// own, lent by a StackSet (the default one unless you pass one).
template <class K, class V, class H = Hash<K>, class Eq = KeyEq<K>>
class HashMap {
    static_assert(std::is_trivially_copyable_v<K> && std::is_trivially_copyable_v<V>,
                  "HashMap keys and values must be trivially copyable (scalars and plain "
                  "structs): they are copied when the table grows. For string keys, use "
                  "std::string_view or topstack::Text views of characters that outlive the map");

public:
    struct Slot {
        K key;
        V value;
    };

    HashMap() : HashMap(default_set()) {}
    explicit HashMap(StackSet& set) : set_(&set), ctrl_(set), slots_(set) {}

    HashMap(const HashMap&) = delete;
    HashMap& operator=(const HashMap&) = delete;

    // The slot holding key, or -1.
    int find(const K& key) const {
        if (cap_ == 0) {
            return -1;
        }
        const std::uint64_t h = H{}(key);
        const unsigned char tag = tag_of(h);
        std::size_t i = h & (cap_ - 1);
        for (std::size_t n = 0; n < cap_; ++n) {
            const unsigned char c = ctrl_[i];
            if (c == kEmpty) {
                return -1;
            }
            if (c == tag && Eq{}(slots_[i].key, key)) {
                return static_cast<int>(i);
            }
            i = (i + 1) & (cap_ - 1);
        }
        return -1;
    }

    bool found(int i) const {
        return i >= 0 && static_cast<std::size_t>(i) < cap_ && is_full(ctrl_[i]);
    }
    bool contains(const K& key) const { return find(key) >= 0; }

    // The value stored for key, or dflt when key is absent.
    V get_or(const K& key, const V& dflt) const {
        const int i = find(key);
        return i >= 0 ? slots_[i].value : dflt;
    }

    V& value(int i) { return slot(i).value; }
    const V& value(int i) const { return const_cast<HashMap*>(this)->slot(i).value; }
    const K& key(int i) const { return const_cast<HashMap*>(this)->slot(i).key; }

    // Inserts key with value, or overwrites the value if key is there. False when
    // TopStack memory ran out (the map is then unchanged).
    bool put(const K& key, const V& value) { return upsert(key, value, true) >= 0; }
    int find_or_put(const K& key, const V& value) { return upsert(key, value, false); }

    int upsert(const K& key, const V& value, bool overwrite) {
        const std::uint64_t h = H{}(key);
        const unsigned char tag = tag_of(h);
        std::size_t free = static_cast<std::size_t>(-1);
        if (cap_ != 0 && deleted_ == 0) {
            std::size_t i = h & (cap_ - 1);
            for (;;) {
                const unsigned char c = ctrl_[i];
                if (c == kEmpty) {
                    free = i;
                    break;
                }
                if (c == tag && Eq{}(slots_[i].key, key)) {
                    if (overwrite) {
                        slots_[i].value = value;
                    }
                    return static_cast<int>(i);
                }
                i = (i + 1) & (cap_ - 1);
            }
        } else if (cap_ != 0) {
            std::size_t i = h & (cap_ - 1);
            for (std::size_t n = 0; n < cap_; ++n) {
                const unsigned char c = ctrl_[i];
                if (c == kEmpty) {
                    if (free == static_cast<std::size_t>(-1)) {
                        free = i;
                    }
                    break;
                }
                if (c == kDeleted) {
                    if (free == static_cast<std::size_t>(-1)) {
                        free = i;
                    }
                } else if (c == tag && Eq{}(slots_[i].key, key)) {
                    if (overwrite) {
                        slots_[i].value = value;
                    }
                    return static_cast<int>(i);
                }
                i = (i + 1) & (cap_ - 1);
            }
        }
        if ((count_ + deleted_ + 1) * 8 > cap_ * 7) {
            // Mostly tombstones: rebuild at the same size; otherwise double.
            std::size_t want = cap_ == 0 ? kMinCap : (count_ + 1) * 8 > cap_ * 4 ? cap_ * 2 : cap_;
            if (!rebuild(want)) {
                return -1;
            }
            free = h & (cap_ - 1);   // the new table has no deleted slots: walk to an empty one
            while (is_full(ctrl_[free])) {
                free = (free + 1) & (cap_ - 1);
            }
        }
        if (ctrl_[free] == kDeleted) {
            --deleted_;
        }
        ctrl_[free] = tag;
        slots_[free].key = key;
        slots_[free].value = value;
        ++count_;
        return static_cast<int>(free);
    }

    // Removes key. False if it was not there.
    bool remove(const K& key) {
        int i = find(key);
        if (i < 0) {
            return false;
        }
        // A slot followed by an empty one can go back to empty: no probe passes through it.
        const std::size_t next = (static_cast<std::size_t>(i) + 1) & (cap_ - 1);
        if (ctrl_[next] == kEmpty) {
            ctrl_[i] = kEmpty;
        } else {
            ctrl_[i] = kDeleted;
            ++deleted_;
        }
        --count_;
        return true;
    }

    // Makes room for n entries without further growth. False when memory ran out.
    bool reserve(std::size_t n) {
        std::size_t want = cap_ == 0 ? kMinCap : cap_;
        while (n * 8 > want * 7) {
            want *= 2;
        }
        return want == cap_ || rebuild(want);
    }

    void clear() {
        for (unsigned char& c : ctrl_) {
            c = kEmpty;
        }
        count_ = 0;
        deleted_ = 0;
    }

    std::size_t size() const { return count_; }
    bool empty() const { return count_ == 0; }
    std::size_t capacity() const { return cap_; }

    template <class F>
    void for_each(F&& f) {
        const unsigned char* c = ctrl_.data();
        Slot* s = slots_.data();
        for (std::size_t i = 0; i < cap_; ++i) {
            if (is_full(c[i])) {
                f(static_cast<const K&>(s[i].key), s[i].value);
            }
        }
    }

private:
    static constexpr unsigned char kEmpty = 0x80;
    static constexpr unsigned char kDeleted = 0xFE;
    static constexpr std::size_t kMinCap = 16;

    static bool is_full(unsigned char c) { return c < 0x80; }
    static unsigned char tag_of(std::uint64_t h) { return static_cast<unsigned char>(h >> 57); }

    Slot& slot(int i) {
        if (!found(i)) [[unlikely]] {
            rule_violation("HashMap: the index does not name an entry (it is -1, or the entry "
                           "was removed or moved when the table grew)");
        }
        return slots_[i];
    }

    void place(const K& key, const V& value) {
        const std::uint64_t h = H{}(key);
        std::size_t i = h & (cap_ - 1);
        while (is_full(ctrl_[i])) {
            i = (i + 1) & (cap_ - 1);
        }
        if (ctrl_[i] == kDeleted) {
            --deleted_;
        }
        ctrl_[i] = tag_of(h);
        slots_[i].key = key;
        slots_[i].value = value;
        ++count_;
    }

    #if defined(__GNUC__) && !defined(__clang__)
    #pragma GCC diagnostic push
    #pragma GCC diagnostic ignored "-Wdangling-pointer"
    #endif
    bool rebuild(std::size_t want) {
        if (want > static_cast<std::size_t>(std::numeric_limits<int>::max())) {
            return false;
        }
        GrowBuf<unsigned char> ctrl(*set_);
        GrowBuf<Slot> slots(*set_);
        unsigned char* c = ctrl.extend(want);
        if (!c) {
            return false;
        }
        Slot* s = nullptr;
        if constexpr (std::is_trivially_default_constructible_v<Slot>) {
            s = slots.extend(want);
        } else {
            for (std::size_t i = 0; i < want; ++i) {
                Slot* p = slots.push(Slot{});
                if (!p) {
                    return false;
                }
                if (i == 0) {
                    s = p;
                }
            }
        }
        if (!s) {
            return false;
        }
        for (std::size_t i = 0; i < want; ++i) {
            c[i] = kEmpty;
        }
        for (std::size_t i = 0; i < cap_; ++i) {
            if (!is_full(ctrl_[i])) {
                continue;
            }
            const Slot& e = slots_[i];
            const std::uint64_t h = H{}(e.key);
            std::size_t j = h & (want - 1);
            while (c[j] != kEmpty) {
                j = (j + 1) & (want - 1);
            }
            c[j] = tag_of(h);
            s[j] = e;
        }
        ctrl_ = static_cast<GrowBuf<unsigned char>&&>(ctrl);
        slots_ = static_cast<GrowBuf<Slot>&&>(slots);
        cap_ = want;
        deleted_ = 0;
        return true;
    }
    #if defined(__GNUC__) && !defined(__clang__)
    #pragma GCC diagnostic pop
    #endif

    StackSet* set_;
    GrowBuf<unsigned char> ctrl_;
    GrowBuf<Slot> slots_;
    std::size_t cap_ = 0;
    std::size_t count_ = 0;
    std::size_t deleted_ = 0;
};

} // namespace topstack
