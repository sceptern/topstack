// V102: common uses of texts
#include <iostream>
#include <string>
#include <algorithm>
#include <vector>
#include <cctype>
#include <iomanip>
std::string caesar(const std::string& in, int k) { std::string out; for (char c : in) { if (std::isupper(c)) out += char('A' + (c - 'A' + k + 26) % 26); else if (std::islower(c)) out += char('a' + (c - 'a' + k + 26) % 26); else out += c; } return out; }
bool palin(const std::string& s) { int i = 0, j = s.size() - 1; while (i < j) { while (i < j && !isalnum(s[i])) i++; while (i < j && !isalnum(s[j])) j--; if (tolower(s[i]) != tolower(s[j])) return false; i++; j--; } return true; }
int lev(const std::string& a, const std::string& b) { int m = a.size(), n = b.size(); std::vector<std::vector<int>> d(m + 1, std::vector<int>(n + 1)); for (int i = 0; i <= m; i++) d[i][0] = i; for (int j = 0; j <= n; j++) d[0][j] = j; for (int i = 1; i <= m; i++) for (int j = 1; j <= n; j++) d[i][j] = std::min({d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] == b[j-1] ? 0 : 1)}); return d[m][n]; }
std::string rle(const std::string& s) { std::string r; for (size_t i = 0; i < s.size();) { size_t j = i; while (j < s.size() && s[j] == s[i]) j++; r += std::to_string(j - i); r += s[i]; i = j; } return r; }
int main() {
    std::string t = "The Quick Brown Fox"; std::string e = caesar(t, 3); std::cout << e << "\n" << caesar(e, -3) << "\n";
    std::cout << std::boolalpha << palin("A man, a plan, a canal: Panama") << " " << palin("hello") << "\n";
    std::cout << lev("kitten", "sitting") << " " << rle("WWWWBBBWWC") << "\n";
    const char* words[] = {"one", "three", "five"}; for (const char* w : words) std::cout << std::setw(8) << w << "|"; std::cout << "\n";
    std::vector<std::string> v{"pear", "fig", "apple"}; for (auto it = v.begin(); it != v.end(); ++it) std::cout << *it << (it + 1 != v.end() ? "," : "\n");
}
