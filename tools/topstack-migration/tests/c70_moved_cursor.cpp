// A cursor passed by reference (`const uint8_t*& cur`) that a helper moves with += has to keep moving in the caller.
#include <cstdint>
#include <cstdio>

static bool read_u32(const uint8_t *&cur, const uint8_t *end, uint32_t &out) { if (cur + 1 > end) { return false; } out = *cur; cur += 1; return true; }
static int parse(const uint8_t *data, size_t size, int &sum) { const uint8_t *end = data + size; uint32_t n = 0; bool ok = false; if (!read_u32(data, end, n)) return -1; while (n > 0) { uint32_t v = 0; if (!read_u32(data, end, v)) return -1; sum += (int)v; n--; } if (data != end) return -1; return 0; }
int main() { uint8_t b[4] = {3, 7, 8, 9}; int s = 0; int r = parse(b, 4, s); printf("%d %d\n", r, s); return 0; }
