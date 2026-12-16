#include <cstdint>
#include <cstdio>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

// V26: RecordBuf::bytes() and read_at. An offset taken with bytes() right before a push
// is where that record starts; read_at reads that one record back. The offset is used
// only by read_at, and the buffer is not truncated or cleared while it is in scope.
struct Move {
    std::int32_t id = 0;
    std::int16_t dx = 0;
};
struct Say {
    std::int32_t id = 0;
    topstack::Text<std::uint8_t> text;
};

void read_back(int n) {
    topstack::RecordBuf<Move, Say> log;
    for (int i = 0; i < n; i++) {
        log.push(Move{i, 1});
    }
    unsigned long long said = log.bytes();
    log.push(Say{n, "hello"});
    unsigned long long moved = log.bytes();
    log.push(Move{n, 3});
    for (int i = 0; i < n; i++) {
        log.push(Move{i, 2});
    }
    int dx = 0;
    log.read_at(moved, topstack::overload{
        [&](const Move& m) { dx = m.dx; },
        [&](const Say&) {},
    });
    int id = -1;
    int len = 0;
    log.read_at(said, topstack::overload{
        [&](const Say& s) {
            id = s.id;
            len = static_cast<int>(s.text.size());
        },
        [&](const auto&) {
            id = -2;
        },
    });
    std::printf("read_back: id %d, %d chars, dx %d\n", id, len, dx);
}
