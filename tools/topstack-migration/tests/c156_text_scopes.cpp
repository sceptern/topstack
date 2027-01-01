// Texts made in a function or a loop are freed there: this program made 900 MB of them before. (check.sh runs it with 200 MB.)
#include <iostream>
#include <string>

int digit_sum(int n) {
    std::string t = std::to_string(n) + ":" + std::to_string(n / 2);
    int sum = 0;
    for (char c : t) if (c != ':') sum += c - '0';
    return sum;
}

bool is_long(unsigned int n) {
    std::string t = std::to_string(n);
    return t.size() > 6;
}

// It calls itself: no Scope of its own (the verifier would refuse it), its texts go with the loop that calls it.
int walk(int n, std::string path) {
    if (n < 10) return static_cast<int>(path.size());
    return walk(n / 10, path + "0") + 1;
}

int main() {
    long long total = 0;
    int longs = 0;
    for (int i = 0; i < 3000000; i++) {
        total += digit_sum(i % 100000);
        if (is_long(static_cast<unsigned int>(i))) longs++;
    }
    std::cout << total << " " << longs << "\n";
    int longest = 0;
    for (int i = 0; i < 2000000; i++) {
        std::string line = "row ";
        line += std::to_string(i);
        if (static_cast<int>(line.size()) > longest) longest = static_cast<int>(line.size());
    }
    std::cout << longest << "\n";
    long long deep = 0;
    for (int i = 0; i < 300000; i++) deep += walk(i, "x");
    std::cout << deep << "\n";
    return 0;
}
