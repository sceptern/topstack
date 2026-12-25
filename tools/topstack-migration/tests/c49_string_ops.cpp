// V78: std::string operations written with the ones Str has
#include <algorithm>
#include <iostream>
#include <string>
using namespace std;
bool isPal(string s) { string r(s.rbegin(), s.rend()); return r == s; }
string upper(string s) { transform(s.begin(), s.end(), s.begin(), ::toupper); return s; }
int main() {
  string a = "hello"; a.insert(0, "oh "); a.erase(2, 1); a.insert(2, "-"); cout << a << endl;
  string b(5, '*'); cout << b << string(3, '-') << endl; char c = 'z'; string d = a + c + "!"; cout << d << endl;
  unsigned long long big = 18446744073709551615ULL; cout << to_string(big) + "." << endl;
  cout << isPal("racecar") << isPal("no") << upper("mixed Case") << endl;
  string e = "banana"; replace(e.begin(), e.end(), 'a', 'o'); cout << e << " "; sort(e.begin(), e.end()); cout << e << " "; e.erase(remove(e.begin(), e.end(), 'n'), e.end()); cout << e << endl;
  cout << d.starts_with("oh") << d.ends_with("!") << endl; int v = 0; for (auto it = a.begin(); it != a.end(); ++it) if (*it == 'l') v++; cout << v << endl;
  e.assign("new"); cout << e << endl; }
