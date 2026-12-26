#include <iostream>
#include <string>
#include <vector>
int count(std::string text, std::string sep = ",", int start = 0) {
    int n = 0;
    if (start < 0 || sep.size() == 0) return 0;
    for (int i = start; i < (int)text.size(); i++) if (text[i] == sep[0]) n++;
    return n;
}
std::string join(const std::vector<std::string>& v, const std::string& sep = ", ") {
    std::string r;
    for (size_t i = 0; i < v.size(); i++) { if (i > 0) r += sep; r += v[i]; }
    return r;
}
int main() {
    std::vector<std::string> v; v.push_back("a"); v.push_back("bc"); v.push_back("d");
    std::cout << join(v) << " " << join(v, "-") << "\n";
    std::cout << count("a,b,c") << count("a;b;c", ";") << count("a,b,c", ",", 2) << "\n";
}
