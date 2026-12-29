// V100: printing through an ostream_iterator, sets of letters, a remove_if with statements
#include <algorithm>
#include <cmath>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>
int main() {
    std::vector<int> v = {16, 7, 9, 10, 25};
    std::copy(v.begin(), v.end(), std::ostream_iterator<int>(std::cout, " ")); std::cout << "\n";
    v.erase(std::remove_if(v.begin(), v.end(), [](const int& i) { int r = static_cast<int>(std::sqrt(static_cast<double>(i))); return r * r != i; }), v.end());
    std::ranges::copy(v, std::ostream_iterator<int>(std::cout, ",")); std::cout << "\n";
    std::string s = "  key=value; ";
    std::size_t a = s.find_first_not_of(" "), b = s.find_last_not_of(" ;"), c = s.find_first_of("=:"), d = s.find_last_of('e');
    std::cout << a << " " << b << " " << c << " " << d << " " << (s.find_first_of("?!") == std::string::npos) << "\n";
    std::cout << s.substr(a, b - a + 1) << "|\n";
    return 0;
}
