// V105: tables of `const char*`, in and outside functions, with their length; a letter given to a text.
#include <cstdio>
#include <cstring>
#include <iostream>
#include <iterator>
#include <string>
const char* names[] = {"zero", "one", "two", "three"};
static const char* const tens[3] = {"ten", "twenty", "thirty"};
struct Unit { const char* name; int size; };
const Unit units[] = {{"m", 1}, {"km", 1000}};
struct Maybe { const char* name; int n; };                     // stays: it is tested for null
const Maybe maybes[] = {{"a", 1}, {nullptr, 2}};
const char* same[] = {"x", "y"};                               // stays: compared as pointers
std::string word(int n) { std::string r; if (n < 4) r = names[n]; else { r = tens[n / 10 - 1]; r += "-"; r += names[n % 10]; } return r; }
const char* day(int n) { static const char* days[] = {"mon", "tue"}; return days[n]; }      // stays: the pointer goes out
int letters(int n) { static const char* kinds[] = {"solid", "gas"}; return (int)std::strlen(kinds[n]); }
std::string first(const std::string& s) { std::string r = "long enough"; if (!s.empty()) { r = s[0]; } return r; }
int main() {
    for (int i : {1, 3, 12, 31}) std::cout << word(i) << "\n";
    for (size_t i = 0; i < std::size(units); i++) std::cout << units[i].name << " " << units[i].size << "\n";
    for (const char* n : names) std::cout << n << ","; std::cout << sizeof(names) / sizeof(names[0]) << names[2][1] << "\n";
    for (const Maybe& m : maybes) std::cout << (m.name ? m.name : "-") << m.n; const char* p = same[1]; std::cout << (p == same[1]) << "\n";
    std::cout << day(1) << letters(0) << first("hello") << first("") << std::endl; std::printf("%s %s\n", names[3], tens[0]);
    std::string s = "abc"; s = s[1]; std::cout << s << "\n";
}
