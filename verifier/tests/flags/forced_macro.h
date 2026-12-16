// Forced in by the build with -include. Every b.push(x) becomes b.data(): nothing is
// pushed, so the file's b[1] = 30 writes past the end of an empty buffer.
#include <topstack/grow_buf.hpp>
#define push(x) data()
