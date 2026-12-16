#include <cstdint>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

struct Hit {
    std::int32_t damage = 0;
};

// A handler may not change the RecordBuf it walks.
void grow(int n) {
    topstack::RecordBuf<Hit> log;
    log.push(Hit{n});
    log.for_each(topstack::overload{
        [&](const Hit& h) {
            log.push(Hit{h.damage + 1});
        },
    });
}
