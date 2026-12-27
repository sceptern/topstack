// V95: const char* that is only read
#include <cstdio>
#include <cstring>
#include <iostream>
#include <string>
const char* title = "Report";
static int count(const char* s, char c) { int n = 0; for (size_t i = 0; i < strlen(s); i++) if (s[i] == c) n++; return n; }
static void show(const char* s, int k = 2) { std::string t(s); printf("%s %d\n", s, k); std::cout << s << " " << t.size() << " " << count(s, 'e') << "\n"; }
int main() { show(title); show("pepper", 3); const char* local = "eel"; show(local); return 0; }
