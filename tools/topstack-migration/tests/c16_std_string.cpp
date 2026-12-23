#include <iostream>
#include <string>
using namespace std;
string repeat(const string& s, int n) {
    string out;
    for (int i = 0; i < n; i++) out += s;
    return out;
}
string reverseWords(string s) {
    string res, cur;
    for (int i = 0; i < (int)s.length(); i++) {
        if (s[i] == ' ') {
            if (!cur.empty()) { if (res.empty()) res = cur; else res = cur + " " + res; }
            cur = "";
        } else cur += s[i];
    }
    if (!cur.empty()) res = cur + " " + res;
    return res;
}
bool pal(const string& s) {
    int i = 0, j = s.size() - 1;
    while (i < j) { if (s[i] != s[j]) return false; i++; j--; }
    return true;
}
int count_char(const string& s, char c) { int n = 0; for (char x : s) if (x == c) n++; return n; }
int main() {
    string a = "ab", b = a;
    b += "c";
    b.push_back('!');
    cout << a << " " << b << " " << a.length() << endl;
    cout << repeat("xy", 3) << "\n";
    string line = "the quick brown fox";
    string t = line.substr(4, 5);
    cout << t << ":" << line.find("quick") << " " << count_char(line, 'o') << endl;
    cout << (pal("racecar") ? "yes" : "no") << " " << (a < b) << (a == "ab") << endl;
    string num = "n=" + to_string(42) + ";";
    cout << num << endl; cout << reverseWords(line) << endl;
    return 0;
}
