// parallel_for, parallel_sum and update_all: tasks read what was there before and write only their own piece.
#include <cstdio>
#include <cstdlib>
#include <topstack/parallel.hpp>
struct Node { int v = 0; Node* next = nullptr; };
struct Out { long long total = 0; int count = 0; };
struct Account { long long balance = 0; int refused = 0; };
static long long weigh(const topstack::GrowBuf<int>& in, std::size_t i) { if (i >= in.size()) { return 0; } return in[i] * 3LL; }
void topstack_main() {
    topstack::Scope s;
    Node* head = nullptr;
    for (int i = 0; i < 10; i++) { Node* n = topstack::make<Node>(Node{i, head}); if (!n) return; head = n; }
    topstack::GrowBuf<Out> out; topstack::GrowBuf<int> in; topstack::GrowBuf<int> twice; topstack::GrowBuf<Account> accounts;
    for (int i = 0; i < 400; i++) { if (!out.push(Out{0, 0})) return; if (!in.push(i)) return; if (!twice.push(0)) return; if (!accounts.push(Account{100, 0})) return; }
    int k = 2;
    topstack::parallel_for(twice, [&](std::size_t i, int& slot) {
        if (i < in.size()) { slot = in[i] * k; }
    });
    topstack::parallel_for(out, [&](std::size_t i, Out& slot) {
        if (i == 3) { return; }
        topstack::Scope mine;
        topstack::GrowBuf<int> seen;
        Node* p = head;
        while (p != nullptr) { if (!seen.push(p->v)) std::abort(); slot.total = slot.total + p->v; p = p->next; }
        slot.count = (int)seen.size();
    });
    long long total = topstack::parallel_sum(in.size(), [&](std::size_t i) { long long w = weigh(in, i); return w; });
    topstack::update_all(accounts, in.size(),
        [&](std::size_t i, topstack::Changes<int>& change) {
            if (i < in.size() && i < accounts.size()) { if (accounts[i].balance > 0) { change(i / 4, in[i]); change(i, -5); } }
        },
        [](Account& a, int amount) { if (a.balance + amount < 0) { a.refused = a.refused + 1; return; } a.balance = a.balance + amount; });
    long long a = out[0].total; int b = out[0].count; int c = twice[1]; long long e = accounts[1].balance;
    std::printf("%lld %d %d %lld %lld\n", a, b, c, total, e);
}
int main() { topstack_main(); return 0; }
