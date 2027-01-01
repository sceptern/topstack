// V105: the digits of a number without a text, and a sorted text.
#include <iostream>
#include <string>
#include <climits>
#include <algorithm>
int main() {
    long total = 0;
    for (int n : {0, 7, -12, 1203, INT_MIN, INT_MAX}) {
        for (char c : std::to_string(n)) { if (c == '-') { std::cout << "minus "; continue; } total += c - '0'; std::cout << c << "."; }
        std::cout << "\n";
    }
    unsigned long long big = 18446744073709551615ull; int k = 0;
    for (const auto& c : std::to_string(big)) if (c > '5') k++; else k += 2;
    std::string s = "the quick brown Fox, \xe9\x80!"; std::sort(s.begin(), s.end());
    std::cout << "\n" << total << " " << k << s << "\n";
}
