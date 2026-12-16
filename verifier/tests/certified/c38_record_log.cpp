#include <cstdio>
#include <topstack/records.hpp>

// V22: RecordBuf empty(), a kind with no fields, pushes in branches, and an undo to a
// mark (the records here have no Text, so the buffer can shrink back to it).
struct Tick {};
struct Move { int x = 0; int y = 0; };

void record_root(int input, bool more) {
    topstack::RecordBuf<Tick, Move> log;
    int total = 0;
    if (log.empty()) total = 1;
    log.push(Move{input, 2});
    if (more) {
        log.push(Tick{});
    }
    auto cut = log.mark();
    log.push(Move{99, 100});
    log.truncate(cut);
    log.for_each(topstack::overload{
        [&](const Tick&) { total = total * 3; },
        [&](const Move& m) { total = total + m.x + m.y; },
    });
    bool none = log.empty();
    std::printf("record_root: %d %d\n", total, none ? 1 : 0);
}

int main() {
    record_root(5, true);
    record_root(7, false);
    return 0;
}
