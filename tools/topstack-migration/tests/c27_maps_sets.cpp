// V75: std::map (string keys too) and std::set as sorted buffers.
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <vector>
void count(std::map<std::string, int>& m, const std::vector<std::string>& ws) { for (const std::string& w : ws) m[w]++; }
int main() {
    std::vector<std::string> ws = {"pear", "fig", "apple", "fig", "pear", "fig"};
    std::map<std::string, int> m;
    count(m, ws);
    m["kiwi"] = 7;
    for (const auto& p : m) std::cout << p.first << "=" << p.second << " ";
    std::cout << m.size() << "\n";
    std::map<int, double> d = {{3, 1.5}, {1, 2.5}, {3, 9.0}};
    d.insert({2, 0.25});
    for (auto& [k, v] : d) { v = v * 2; std::cout << k << ":" << v << " "; }
    if (d.find(2) != d.end() && d[2] > 0.1) std::cout << "two ";
    if (d.count(9) == 0) std::cout << "no nine\n";
    d.erase(1);
    for (std::map<int, double>::iterator it = d.begin(); it != d.end(); ++it) std::cout << it->first << "," << it->second << " ";
    std::set<int> s;
    for (int i = 0; i < 20; i++) s.insert(i * i % 13);
    s.erase(4);
    for (int x : s) std::cout << x << " ";
    auto it = m.find("fig");
    if (it != m.end()) std::cout << it->second;
    std::cout << (s.count(9) ? " nine" : " none") << std::endl;
    return 0;
}
