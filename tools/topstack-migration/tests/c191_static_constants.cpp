// V105: a static constant inside a function is an ordinary constant, one that changes is a static of the file.
#include <cstdio>
#include <vector>

static int shade(int x) {
    static const int limit = 24;
    static constexpr double scale = 2.5;
    static const char mark = 'a';
    const static unsigned k = 3u;
    static int calls = 0;
    calls++;
    return x > limit ? static_cast<int>(x * scale > 100 ? k : 7) + calls : mark;
}

int main() {
    std::vector<int> v;
    v.push_back(3);
    static const int big = 7 * 3;
    int a = shade(v[0]);
    int b = shade(30);
    std::printf("%d %d %d\n", a, b, big);
}
