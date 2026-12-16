#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

struct Tick {};
struct Move {
    std::int32_t id = 0;
    std::int16_t dx = 0;
    std::int16_t dy = 0;
};
struct Say {
    std::int32_t id = 0;
    topstack::Text<std::uint8_t> text;
};

void records_demo(int n) {
    topstack::RecordBuf<Tick, Move, Say> log;
    for (int i = 0; i < n; i++) {
        log.push(Move{i, 1, -1});
        if (i % 4 == 0) log.push(Say{i, "hello"});
        if (i % 5 == 0) log.push(Tick{});
    }
    int ticks = 0;
    int x = 0;
    int y = 0;
    int chars = 0;
    log.for_each(topstack::overload{
        [&](const Move& m) {
            x = x + m.dx;
            y = y + m.dy;
        },
        [&](const Say& s) {
            for (int k = 0; k < 300; k++) {
                if (k < s.text.size()) {
                    if (s.text[k] == 'l') return;
                    chars = chars + 1;
                }
            }
        },
        [&](const auto&) {
            ticks = ticks + 1;
        },
    });
    std::printf("records_demo: %d ticks, at (%d, %d), %d chars before an l\n", ticks, x, y, chars);
}
