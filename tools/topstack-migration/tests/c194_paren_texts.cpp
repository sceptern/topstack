// V105: a text started with parentheses.
#include <iostream>
#include <string>
#include <vector>
static std::string cut(const std::string& s, int k) {
    std::string t;
    for (int i = 0; i < 4; i++) t += s;
    std::string out( t.substr( 0 , 2 * k ) ) ;
    if (k < 9) return out;
    std::string again(out);
    std::string word("a (b) \"c\"");
    return again + word;
}
int main() {
    std::vector<std::string> v;
    v.push_back(cut("abc", 3));
    v.push_back(cut("xy", 10));
    std::string stars(3, '*');
    for (const std::string& s : v) std::cout << s << "|";
    std::cout << stars << "\n";
}
