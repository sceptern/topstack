#include <cstdint>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

struct Hit {
    std::int32_t damage = 0;
};

// Handlers capture by reference, [&]: a copy would not see the changes it makes.
void copies(int n) {
    topstack::RecordBuf<Hit> log;
    log.push(Hit{n});
    int hp = 100;
    log.for_each(topstack::overload{
        [=](const Hit& h) {
            int left = hp - h.damage;
            (void)left;
        },
    });
}
