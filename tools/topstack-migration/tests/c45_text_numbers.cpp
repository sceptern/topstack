// V78: std::stoi and std::stoll, and a choice between two strings
#include <iostream>
#include <string>
using namespace std;
int sumDigits(string s) { int t = 0; for (int i = 0; i < (int)s.size(); i++) t += stoi(s.substr(i, 1)); return t; }
int main() { string a = "42", b = " -17", c = "12abc"; cout << stoi(a) + stoi(b) << " " << stoi(c) << " " << stoll("-9223372036854775808") << " " << stoi("-2147483648") << endl; cout << sumDigits("98765") << endl; bool ok = stoi(a) > 0; string m = a + "!"; cout << (ok ? "PASS " + m : "FAIL " + m) << endl; }
