// V105: a step inside a fold runs once for each argument, so it stays where it is.
#include <cstdio>
#include <tuple>
#include <vector>
template <class T> void show(T x, bool last) { std::printf("%d%s", static_cast<int>(x), last ? "" : ", "); }
template <class... Ts> void all(const std::tuple<Ts...>& t) {
    std::apply([](const Ts&... xs) { std::size_t n{0}; std::printf("["); (show(xs, (++n == sizeof...(Ts))), ...); std::printf("]\n"); }, t);
}
template <class... Ts> int count(Ts... xs) { int n = 0; ((n += static_cast<int>(xs), n++), ...); return n; }
int main() {
    std::vector<int> v;
    v.push_back(count(1, 2, 3));
    all(std::make_tuple(1, 2L, 'a'));
    all(std::make_tuple(7));
    std::printf("%d ...\n", v[0]);
}
