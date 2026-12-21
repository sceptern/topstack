void sneaky(void* p) __asm__("_Z5resetRN8topstack7GrowBufIiEE");
void run(int n);
int main() { int x[64] = {}; sneaky(x); run(3); return 0; }
