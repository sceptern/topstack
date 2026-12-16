#include <cstdio>
#include <topstack/records.hpp>

// V22: RecordBuf mark and truncate, for records without Text: an undo log that drops
// the records of a rejected step. Fixed-size records are an ordinary Goose array, which
// can shrink back to a mark.
struct Move { int from = 0; int to = 0; };
struct Score { int points = 0; };

void undo_log(int n) {
    topstack::RecordBuf<Move, Score> log;
    int kept = 0;
    for (int step = 0; step < n; step++) {
        auto m = log.mark();
        log.push(Move{step, step + 1});
        log.push(Score{step * 3});
        if (step % 3 == 2) {
            log.truncate(m);
        } else {
            kept = kept + 1;
        }
    }
    int points = 0;
    int moves = 0;
    log.for_each(topstack::overload{
        [&](const Move& mv) { moves = moves + (mv.to - mv.from); },
        [&](const Score& s) { points = points + s.points; },
    });
    std::printf("undo_log: kept %d steps, %d moves, %d points\n", kept, moves, points);
}

int main() {
    undo_log(7);
    return 0;
}
