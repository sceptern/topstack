#include <topstack/records.hpp>

// V22: mark and truncate need fixed-size records; a record kind with Text has a size of
// its own, and Goose cannot drop such records from the end of their array.
struct Note { int at = 0; topstack::Text<unsigned char> text; };

void undo(int n) {
    topstack::RecordBuf<Note> log;
    auto m = log.mark();
    for (int i = 0; i < n; i++) log.push(Note{i, "x"});
    log.truncate(m);
}
