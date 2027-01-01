// V105: string streams with std::hex, std::oct and a fill letter; later() stays: how it prints depends on how often the loop ran.
#include <iostream>
#include <iomanip>
#include <sstream>
#include <string>
#include <vector>
#include <cstdint>
std::string to_hex(int32_t n) { std::stringstream s; s << std::setfill('0') << std::setw(8) << std::hex << n; return s.str(); }
std::string bytes(const std::vector<unsigned>& v) { std::ostringstream o; for (unsigned b : v) o << std::hex << std::setw(2) << std::setfill('0') << b; return o.str(); }
std::string mixed(long a, short b) { std::ostringstream o; o << a << ' ' << std::hex << a << '/' << b << std::dec << '/' << b << std::uppercase << std::hex << ' ' << a; o << std::setw(6) << 255; return o.str(); }
std::string later(int n) { std::ostringstream o; for (int i = 0; i < n; i++) { o << i * 11 << ","; if (i == 2) o << std::hex; } o << 30; return o.str(); }
std::string oct(unsigned n) { std::ostringstream o; o << std::oct; o << n << "|"; o << std::setw(5) << n + 1; return o.str(); }
int main() {
    std::cout << to_hex(42) << to_hex(-1) << " " << to_hex(0) << "\n" << bytes({1, 255, 16, 4096}) << "\n";
    std::cout << mixed(-5, -2) << "\n" << later(5) << "\n" << later(1) << "\n" << oct(64) << "\n";
}
