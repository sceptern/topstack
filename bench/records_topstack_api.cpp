// Goose's records benchmark (bench/goose/records_var.goose) with topstack's RecordBuf:
// the same layout as records_topstack.cpp, written with RecordBuf instead of byte
// offsets. Each record is a one-byte tag and its fields, packed; a Say's text sits
// inline behind a one-byte length.
#include "bench.h"
#include <topstack/records.hpp>

struct Tick {};
struct Move { int32_t id; int16_t dx, dy; };
struct Say  { int32_t id; topstack::Text<uint8_t> text; };
struct Quit { int32_t id; uint8_t code; };

int main() {
    topstack::RecordBuf<Tick, Move, Say, Quit> log;
    long long count = 0;
    uint64_t r = 12345;
    for (long long i = 0; i < BENCH_N; i++) {
        r = xs_next(r);
        uint64_t k = xs_mod(r, 8);
        int32_t id = (int32_t)xs_mod(r >> 3, 100000);
        if (k < 4) {
            log.push(Move{id, (int16_t)((long long)xs_mod(r >> 20, 201) - 100),
                              (int16_t)((long long)xs_mod(r >> 40, 201) - 100)});
        } else if (k < 6) {
            uint64_t w = xs_next(r);                       // the word's own chain
            unsigned n = 4 + (unsigned)xs_mod(w, 12);
            Say s = log.push(Say{id, topstack::room(n)});
            for (unsigned j = 0; j < n; j++) {
                w = xs_next(w);
                s.text[j] = (char)('a' + xs_mod(w, 26));
            }
        } else if (k < 7) {
            log.push(Quit{id, (uint8_t)xs_mod(r >> 20, 256)});
        } else {
            log.push(Tick{});
        }
        count++;
    }

    long long total = 0;
    for (int pass = 0; pass < 4; pass++) {
        log.for_each(topstack::overload{
            [&](const Tick&)   { total += 1; },
            [&](const Move& m) { total += m.id + m.dx + m.dy; },
            [&](const Say& s)  { total += s.id + (long long)s.text.size() + (unsigned char)s.text[0]; },
            [&](const Quit& q) { total += q.id + q.code; },
        });
    }
    emit(count);
    emit(total);
    return 0;
}
