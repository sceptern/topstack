// Each function uses an object after deleting it, on a path the check has to follow.
int d1(int n) { int* p = new int(1); int s = 0; for (int i = 0; i < n; i++) { s += *p; if (i == 1) delete p; } return s; }
int d2(int n) { int* p = new int(n); if (n > 1) delete p; return *p; }
int d3(int n) { int* p = new int(n); int** pp = &p; delete p; return **pp; }
int d4(int n) { int* p = new int(n); int* q = p; delete p; p = nullptr; return *q; }
int d5(int n) { int* p = new int(n); while (n-- > 0) { if (n == 2) { delete p; continue; } *p += 1; } return 0; }
int main() { return 0; }
