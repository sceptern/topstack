// V105: `auto s = std::string{};`, and a pointer to an element that is only looked through.
#include <cstdio>
#include <string>
#include <vector>
struct Node { int value = 0; int next = 0; };
static std::string make() { return "made"; }
static int walk(std::vector<Node>& v) {
    int s = 0;
    for (std::size_t i = 0; i < v.size(); i++) {
        Node* n = &v[i];
        n->value = n->value + 1;
        if (n->next > 0) { Node* m = &v[n->next]; s += m->value * 10; }
        s += (*n).value;
    }
    return s;
}
int main() {
    auto s = std::string{};
    auto v = std::vector<Node>(4);
    auto w = std::vector<int>{3, 4};
    auto t = make();
    const auto u = std::string("fixed");
    auto sum = std::string("a") + "b";
    for (int i = 0; i < 4; i++) { Node* n = &v[i]; n->value = i; n->next = i % 2; }
    s += "x" + t;
    int k = walk(v);
    std::printf("%d %d %d %s %s %s\n", k, w[0] + w[1], v[1].value, s.c_str(), u.c_str(), sum.c_str());
}
