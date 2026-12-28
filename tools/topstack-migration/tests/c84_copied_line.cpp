// V97: the line that a regular expression reads stays a std::string; its copy in Event is a topstack::Str
#include <algorithm>
#include <iostream>
#include <regex>
#include <sstream>
#include <string>
#include <vector>
struct Event { std::string label; int year = 0; bool operator<(const Event& o) const { return year < o.year; } };
static std::vector<Event> read(const std::string& text) {
    std::vector<Event> all; std::istringstream in(text); std::regex pat("([0-9]+)"); std::smatch m; std::string line;
    while (std::getline(in, line)) { if (std::regex_search(line, m, pat)) { int y = std::stoi(m[1].str()); all.push_back(Event{line, y}); } }
    return all;
}
int main() {
    std::vector<Event> v = read("moon 1969\nflight 1903\nno year\nweb 1991");
    std::sort(v.begin(), v.end());
    for (std::size_t i = 0; i < v.size(); i++) std::cout << v[i].year << " " << v[i].label << "\n";
    return 0;
}
