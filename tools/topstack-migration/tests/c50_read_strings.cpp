// V78: strings read from the input
#include <iostream>
#include <string>
using namespace std;
int main() { int n = 0; string name; cout << "n? "; cin >> n >> name; cout << n << ":" << name << endl; string line; getline(cin, line); int k = 0; while (getline(cin, line)) { k++; cout << k << " [" << line << "]" << endl; } }
