#include <cstdint>
#include <topstack/grow_buf.hpp>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

struct Hit {
    std::int32_t damage = 0;
};

// Inside a handler, `return;` ends only the handler: a failed push could not stop the run.
void collect(int n) {
    topstack::RecordBuf<Hit> log;
    log.push(Hit{n});
    topstack::GrowBuf<int> out;
    log.for_each(topstack::overload{
        [&](const Hit& h) {
            if (!out.push(h.damage)) return;
        },
    });
}
