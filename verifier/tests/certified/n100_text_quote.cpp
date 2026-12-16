#include <cstdint>
#include <topstack/records.hpp>
#include <topstack/stack.hpp>

struct Say {
    std::int32_t id = 0;
    topstack::Text<std::uint8_t> text;
};

// A Text is pushed with a plain literal: printable, no quote or backslash.
void quote(int n) {
    topstack::RecordBuf<Say> log;
    log.push(Say{n, "say \"hi\""});
}
