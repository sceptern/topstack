#include <iostream>
#include <string>
#include <vector>
struct Item { std::string name; int qty; std::string note; };
class Shop {
    std::vector<Item> items;
    int total = 0;
public:
    void add(const std::string& name, int q) { Item it; it.name = name; it.qty = q; it.note = name + "!"; items.push_back(it); total += q; }
    int find(const std::string& name) const { for (size_t i = 0; i < items.size(); i++) if (items[i].name == name) return i; return -1; }
    void show() const { for (size_t i = 0; i < items.size(); i++) std::cout << items[i].name << " x" << items[i].qty << " " << items[i].note << "\n"; }
};
std::vector<std::string> split(const std::string& s, char d) {
    std::vector<std::string> out;
    std::string cur;
    for (char c : s) { if (c == d) { out.push_back(cur); cur.clear(); } else cur += c; }
    out.push_back(cur);
    return out;
}
int main() {
    Shop s;
    std::vector<std::string> w = split("apple,pear,plum", ',');
    for (size_t i = 0; i < w.size(); i++) s.add(w[i], (int)i + 1);
    s.show();
    std::cout << s.find("pear") << " " << s.find("kiwi") << std::endl;
    std::string all;
    for (size_t i = 0; i < w.size(); i++) { if (i) all += "-"; all += w[i]; }
    std::cout << all << std::endl;
    return 0;
}
