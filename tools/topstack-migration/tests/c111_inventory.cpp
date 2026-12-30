// V102: a map whose values are structs with a text; if with a first statement
#include <iostream>
#include <map>
#include <string>
#include <vector>
#include <algorithm>
struct Item { std::string name; int qty; double price; };
class Inventory {
    std::map<std::string, Item> items;
public:
    void add(const Item& i) { if (auto it = items.find(i.name); it != items.end()) it->second.qty += i.qty; else items[i.name] = i; }
    bool remove(const std::string& n, int q) { auto it = items.find(n); if (it == items.end() || it->second.qty < q) return false; it->second.qty -= q; if (it->second.qty == 0) items.erase(it); return true; }
    double total() const { double t = 0; for (const auto& [n, i] : items) t += i.qty * i.price; return t; }
    std::vector<Item> sorted() const { std::vector<Item> v; for (const auto& p : items) v.push_back(p.second); std::sort(v.begin(), v.end(), [](const Item& a, const Item& b) { return a.price < b.price; }); return v; }
};
int main() {
    Inventory inv; inv.add({"apple", 3, 0.5}); inv.add({"pear", 2, 0.75}); inv.add({"apple", 4, 0.5});
    std::cout << inv.remove("apple", 7) << inv.remove("kiwi", 1) << " " << inv.total() << "\n";
    inv.add(Item{"fig", 10, 0.1}); for (const Item& i : inv.sorted()) std::cout << i.name << " x" << i.qty << "\n";
}
