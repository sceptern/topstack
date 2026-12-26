// Expression trees built by a parser, all in one arena made of blocks.
#include <cctype>
#include <cstddef>
#include <iostream>
#include <memory>
#include <string>
#include <vector>
class Arena {
public:
    void* alloc(std::size_t n) {
        n = (n + 7) & ~std::size_t(7);
        if (blocks.empty() || used + n > kBlock) {
            blocks.push_back(std::make_unique<char[]>(kBlock));
            used = 0;
        }
        void* p = blocks.back().get() + used;
        used += n;
        return p;
    }
private:
    static constexpr std::size_t kBlock = 4096;
    std::vector<std::unique_ptr<char[]>> blocks;
    std::size_t used = 0;
};
struct Expr {
    char op;
    int value;
    Expr* lhs;
    Expr* rhs;
};
class Parser {
    Arena& arena;
    const std::string& src;
    std::size_t pos = 0;
    Expr* make(char op, int value, Expr* l, Expr* r) {
        Expr* e = new (arena.alloc(sizeof(Expr))) Expr;
        e->op = op;
        e->value = value;
        e->lhs = l;
        e->rhs = r;
        return e;
    }
    Expr* primary() {
        if (pos < src.size() && src[pos] == '(') {
            ++pos;
            Expr* e = sum();
            ++pos;
            return e;
        }
        int v = 0;
        while (pos < src.size() && std::isdigit(src[pos])) v = v * 10 + (src[pos++] - '0');
        return make('n', v, nullptr, nullptr);
    }
    Expr* product() {
        Expr* e = primary();
        while (pos < src.size() && src[pos] == '*') {
            ++pos;
            e = make('*', 0, e, primary());
        }
        return e;
    }
public:
    Parser(Arena& a, const std::string& s) : arena(a), src(s) {}
    Expr* sum() {
        Expr* e = product();
        while (pos < src.size() && src[pos] == '+') {
            ++pos;
            e = make('+', 0, e, product());
        }
        return e;
    }
};
int eval(const Expr* e) {
    if (e->op == 'n') return e->value;
    int a = eval(e->lhs), b = eval(e->rhs);
    return e->op == '+' ? a + b : a * b;
}
int main() {
    Arena arena;
    std::string text = "2*(3+4)+5*6";
    Parser p(arena, text);
    std::cout << eval(p.sum()) << std::endl;
}
