// V104: std::to_string of a double, an ostringstream with setprecision, setw of texts
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
std::string show(const std::vector<double>& v) { std::string r = "["; for (std::size_t i = 0; i < v.size(); ++i) { if (i > 0) r += ", "; r += std::to_string(v[i]); } return r + "]"; }
std::string money(double x) { std::ostringstream os; os << std::fixed << std::setprecision(2) << x << " EUR" << std::setw(9) << x; return os.str(); }
std::string plain(double x, bool b) { std::ostringstream os; os << x << '/' << b << '/' << 1.0e10 << '/' << 0.1 + 0.2; return os.str(); }
int part1() { std::vector<double> v{1, 2.5, -0.125, 1e20}; std::cout << show(v) << '\n' << money(3.14159) << '\n' << plain(1.0 / 3, true) << '\n'; unsigned long long big = 18446744073709551615ULL; std::string s = std::to_string(big) + "u" + std::to_string(7UL); std::cout << s << '\n';
    return 0;
}
int main() { part1(); return 0; }
