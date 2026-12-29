// V100: a vector by value that the function only reads is the caller's own, with no copy, so what is known of its items stays known; and a text printed
// with setw needs no std::string.
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

std::vector<int> scale_down(std::vector<int> top, std::vector<int> bottom) {
    std::vector<int> out;
    out = top;
    int first = bottom[0];
    for (int i = 0; i < out.size(); i++) out[i] /= first;
    return out;
}

int rises(std::string s) {
    int n = 0;
    for (int i = 1; i < s.size(); i++) if (s[i - 1] < s[i]) n++;
    return n;
}

int main() {
    std::vector<int> a = {12, -42, 0, -9};
    std::vector<int> b = {3, -3};
    std::vector<int> c = scale_down(a, b);
    for (int x : c) std::cout << x << " ";
    std::cout << std::endl;
    std::vector<std::string> words = {"abc", "zebra", ""};
    std::cout << std::left << std::setw(10) << "word" << "rises" << std::endl;
    std::cout << std::string(15, '=') << std::endl;
    for (std::string w : words) std::cout << std::left << std::setw(10) << w << rises(w) << std::endl;
}
