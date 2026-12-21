// Strings used as sequences of chars: read by index, built with push_back and +=,
// passed to helpers, and printed.
#include <iostream>
#include <string>
using namespace std;

int count_vowels(const string& s) {
    int n = 0;
    for (int i = 0; i < (int)s.length(); i++) {
        char c = s[i];
        if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u') n++;
    }
    return n;
}

bool all_lower(string s) {
    if (s.empty()) return false;
    for (char c : s) {
        if (c < 'a' || c > 'z') return false;
    }
    return true;
}

void reverse_into(const string& s, string& out) {
    for (int i = (int)s.size() - 1; i >= 0; i--) {
        out.push_back(s[i]);
    }
}

int main() {
    string word = "education";
    cout << "word: " << word << "\n";
    cout << count_vowels(word) << " vowels\n";
    cout << all_lower("hello") << " " << all_lower(word) << " " << all_lower("Hi") << "\n";
    string rev;
    reverse_into(word, rev);
    rev += '!';
    rev += "?!";
    cout << rev << endl;
    rev.pop_back();
    cout << rev << " " << rev.size() << endl;
    return 0;
}
