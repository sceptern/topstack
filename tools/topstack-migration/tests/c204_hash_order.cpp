// V105: an unordered_map with texts as keys is gone over in the order it was: a Str has the hash of the same std::string.
#include <iostream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
struct Info { int kind = 0; double rating = 0.0; };
int main() {
    std::unordered_map<std::string, Info> horses = {{"A", {0, 1.5}}, {"B", {1, 2.5}}, {"C", {0, 3}}, {"a longer name than sixteen", {1, 4}}, {"E", {0, 5}}, {"F", {1, 6}}};
    horses["G" + std::string("H")].rating += 4.0;
    std::vector<std::pair<std::string, Info>> all(horses.begin(), horses.end());
    for (const auto& p : all) std::cout << p.first << " " << p.second.rating << "\n";
    std::unordered_set<std::string> seen{"x", "yy", "zzz"};
    for (const std::string& s : seen) std::cout << s << " ";
    std::cout << "\n";
}
