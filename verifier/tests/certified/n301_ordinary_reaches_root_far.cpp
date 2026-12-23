// V70: As n299, through another function.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <topstack/stack.hpp>
#include <topstack/grow_buf.hpp>
struct OptionData { float s = 0.0f; float strike = 0.0f; int OptionType = 0; };
void root(int n);
static void again() { root(0); }
static FILE*& topstack_file() { again(); static FILE* p = nullptr; return p; }
static char*& topstack_name() { static char* p = nullptr; return p; }
static topstack::GrowBuf<OptionData> data;
static topstack::GrowBuf<float> prices;
static int numOptions = 0;
static int nThreads = 0;
static void work(int tid) {
    int start = tid * (numOptions / nThreads);
    int end = start + (numOptions / nThreads);
    int i = start;
    while (i < end) { prices[i] = data[i].s * std::sqrt(data[i].strike); i++; }
}
void root(int n) {
    topstack::Scope sc;
    numOptions = n;
    nThreads = 1;
    data.clear();
    prices.clear();
    int rv = 0;
    int k = 0;
    while (k < numOptions) {
        float s = 0.0f;
        float t = 0.0f;
        { float a = 0, b = 0; rv = std::fscanf(topstack_file(), "%f %f", &a, &b); s = a; t = b; }
        if (rv != 2) { std::printf("bad %s\n", topstack_name()); std::fclose(topstack_file()); std::exit(1); }
        if (!data.push(OptionData{s, t, 1})) return;
        if (!prices.push(0.0f)) return;
        k++;
    }
    std::fclose(topstack_file());
    work(0);
    topstack_file() = std::fopen("out", "w");
    if (topstack_file() == nullptr) { std::exit(1); }
    k = 0;
    while (k < numOptions) { double shown = prices[k]; std::fprintf(topstack_file(), "%f\n", shown); k++; }
}
int main(int argc, char** argv) {
    topstack_file() = std::fopen(argv[1], "r"); topstack_name() = argv[1];
    int n = 0; if (std::fscanf(topstack_file(), "%d", &n) != 1) return 1;
    root(n); }
