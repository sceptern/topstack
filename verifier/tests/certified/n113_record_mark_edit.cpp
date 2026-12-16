#include <topstack/records.hpp>

// V22 rejected this: a marked RecordBuf's records are bound by value in the mirror. V24
// certifies it: each edited record is written back whole through the element.
struct Tick { int at = 0; };

void undo_edit(int n) {
    topstack::RecordBuf<Tick> log;
    auto m = log.mark();
    for (int i = 0; i < n; i++) log.push(Tick{i});
    log.edit(topstack::overload{
        [&](Tick& t) { t.at = t.at + 1; },
    });
    log.truncate(m);
}
