#include <cstdint>
#include <topstack/records.hpp>

// V26: an offset from bytes() is used only by read_at: a computed offset may fall inside
// a record.
struct Move {
    std::int32_t id = 0;
};

void inside(int n) {
    topstack::RecordBuf<Move> log;
    unsigned long long at = log.bytes();
    log.push(Move{n});
    log.push(Move{n + 1});
    unsigned long long next = at + 1;
    int id = 0;
    log.read_at(next, topstack::overload{
        [&](const Move& r) { id = r.id; },
    });
}
