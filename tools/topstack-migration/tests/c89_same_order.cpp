// V100: a call keeps its place in a print, a member made by a function, a sort that counts its questions, a to_string of the program's own
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
static int asked = 0;
static int cut(std::string& s) { s.erase(s.size() - 1); return static_cast<int>(s.size()); }
static int loud(int x) { std::cout << "[" << x << "]"; return x + 1; }
static bool less_asked(const int& a, const int& b) { asked++; std::cout << a << "?" << b << " "; return a < b; }
static std::string to_string(int base, int n) { std::string s; for (; n != 0; n /= base) { s += static_cast<char>('0' + n % base); } std::reverse(s.begin(), s.end()); return s; }
static std::vector<int> up_to(int n, int from) { std::vector<int> r; for (int i = 0; i < n; i++) { r.push_back(i + from); } return r; }
struct State { std::vector<int> values, marks; State(int n) : values(up_to(n, 1)), marks(n, 7) {} int sum() const { int s = 0; for (int v : values) s += v; for (int m : marks) s += m; return s; } };
int main() {
    std::string s = "abcd";
    std::cout << "s " << s << " " << cut(s) << " " << s << " " << cut(s) << "\n";
    std::cout << "a" << loud(1) << "b" << loud(2) << "\n";
    std::vector<int> v = {5, 2, 9, 1};
    std::sort(v.begin(), v.end(), less_asked);
    std::cout << "\n" << asked << " " << v[0] << v[3] << "\n";
    State st(4);
    std::cout << st.sum() << " " << to_string(2, 10) << " " << std::to_string(77) << "\n";
    return 0;
}
