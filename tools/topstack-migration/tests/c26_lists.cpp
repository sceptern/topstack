// V75: a std::list and a std::deque that are only added to, walked, sorted and read.
#include <deque>
#include <iostream>
#include <list>
#include <string>
struct Item { int id; int n; };
std::list<int> squares(int n) { std::list<int> l; for (int i = 0; i < n; i++) l.push_back((i * 7) % 11); return l; }
int sum(const std::list<int>& l) { int s = 0; for (std::list<int>::const_iterator i = l.begin(); i != l.end(); ++i) s += *i; return s; }
int main() {
    std::list<int> l = squares(9);
    l.sort();
    for (int x : l) std::cout << x << " ";
    l.reverse();
    std::cout << sum(l) << " " << l.front() << " " << l.back() << "\n";
    std::deque<Item> d;
    for (int i = 0; i < 4; i++) d.push_back(Item{i, i * i});
    for (const Item& it : d) std::cout << it.id << ":" << it.n << " ";
    std::cout << d.size() << std::endl;
}
