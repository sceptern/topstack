#include <cstdint>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

struct Hit {
    std::int32_t damage = 0;
};
struct Heal {
    std::int32_t amount = 0;
};

// Every kind needs a handler, or there is a catch-all [&](const auto&) {}. (Here C++
// itself rejects the call: for_each's static_assert.)
void total(int n) {
    topstack::RecordBuf<Hit, Heal> log;
    log.push(Hit{n});
    int hp = 0;
    log.for_each(topstack::overload{
        [&](const Hit& h) {
            hp = hp - h.damage;
        },
    });
}
