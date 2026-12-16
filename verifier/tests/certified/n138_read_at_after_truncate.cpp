#include <cstdint>
#include <topstack/records.hpp>

// V26: an offset from bytes() stops being a record's start once the buffer is truncated
// to before it (later pushes put other records there, of other sizes): read_at is
// certified only where no truncate or clear comes between.
struct Move {
    std::int32_t id = 0;
};
struct Say {
    std::int32_t id = 0;
    topstack::Text<std::uint8_t> text;
};

void stale(int n) {
    topstack::RecordBuf<Move, Say> log;
    auto m = log.mark();
    unsigned long long at = log.bytes();
    log.push(Move{n});
    log.truncate(m);
    log.push(Say{n, "a longer record"});
    int id = 0;
    log.read_at(at, topstack::overload{
        [&](const Move& r) { id = r.id; },
        [&](const auto&) {},
    });
}
