// Goose's words benchmark (bench/goose/words.goose) with topstack::HashMap counting the
// words, the counterpart of Goose's words_dictionary.goose (Goose's dictionary type).
// Everything up to the counting is as in words_topstack.cpp. The keys are string_views
// of the [length byte][letters] records, so no key is copied or allocated, and the map
// grows from 16 slots as the words arrive, as Goose's dictionary does. HashMap hashes
// text keys with Goose's string hash.
#include "bench.h"
#include <topstack/grow_buf.hpp>
#include <topstack/hash_map.hpp>

#include <string_view>

#include <cstdlib>
#include <cstring>

using topstack::GrowBuf;

static const int MAXW = 20;

struct DictWord { uint8_t len; char b[MAXW]; };

template <class T> static T* need(T* p) { if (!p) std::abort(); return p; }

int main() {
    const long long n = BENCH_N;
    const long long vocab = n / 10 + 16;
    uint64_t r = 12345;

    // A vocabulary of fixed-capacity words, so it stays randomly indexable.
    GrowBuf<DictWord> dict;
    for (long long i = 0; i < vocab; i++) {
        DictWord* w = need(dict.push());
        r = xs_next(r);
        long long len = 3 + (long long)xs_mod(r, 12);
        for (long long j = 0; j < len; j++) { r = xs_next(r); w->b[j] = (char)('a' + xs_mod(r, 26)); }
        w->len = (uint8_t)len;
    }
    // A text of N words drawn with a skew towards the front of the vocabulary.
    GrowBuf<char> text;
    for (long long i = 0; i < n; i++) {
        r = xs_next(r);
        uint64_t a = xs_mod(r, (uint64_t)vocab);
        const DictWord& w = dict[(size_t)((a * a) / (uint64_t)vocab)];
        char* p = need(text.extend(w.len + 1u));
        std::memcpy(p, w.b, w.len);
        p[w.len] = ' ';
    }
    // Split into one contiguous block of [length][letters] records.
    GrowBuf<unsigned char> words;
    long long count = 0;
    const char* t = text.begin();
    const size_t tl = text.size();
    for (size_t i = 0; i < tl; ) {
        size_t start = i;
        while (i < tl && t[i] != ' ') i++;
        size_t len = i - start;
        if (len > 0) {
            unsigned char* w = need(words.extend(1 + len));
            w[0] = (unsigned char)len;
            std::memcpy(w + 1, t + start, len);
            count++;
        }
        while (i < tl && t[i] == ' ') i++;
    }
    // Count in a topstack::HashMap keyed by views of the records.
    topstack::HashMap<std::string_view, int32_t> counts;
    for (const unsigned char* w = words.begin(); w < words.end(); w += 1 + w[0]) {
        std::string_view key(reinterpret_cast<const char*>(w + 1), w[0]);
        int i = counts.find_or_put(key, 0);
        if (i < 0) std::abort();
        counts.value(i) += 1;
    }
    long long distinct = (long long)counts.size();
    long long total = 0;
    counts.for_each([&](std::string_view k, int32_t& c) {
        total += (long long)c * ((long long)k.size() + (unsigned char)k[0]);
    });
    emit(count);
    emit(distinct);
    emit(total);
    return 0;
}
