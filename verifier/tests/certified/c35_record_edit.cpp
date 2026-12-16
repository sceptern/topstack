#include <cstdint>
#include <cstdio>
#include <topstack/records.hpp>

// V21: RecordBuf edit and clear.
struct Hit { int target = 0; int damage = 0; };
struct Heal { int target = 0; int amount = 0; };

void log_play(int n) {
    topstack::RecordBuf<Hit, Heal> log;
    for (int i = 0; i < n; i++) {
        log.push(Hit{i % 4, i});
        if (i % 3 == 0) log.push(Heal{i % 4, 2});
    }
    log.edit(topstack::overload{
        [&](Hit& h) { h.damage = h.damage * 2; },
        [&](Heal& h) {
            if (h.amount > 1) return;
            h.amount = h.amount + 1;
        },
    });
    int total = 0;
    log.for_each(topstack::overload{
        [&](const Hit& h) { total = total + h.damage; },
        [&](const auto&) {},
    });
    log.clear();
    std::printf("%d\n", total);
}
