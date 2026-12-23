// V69 (topstack::Str): main gives a string to a root and reads the one it gets back.
#include <cstdio>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>
void upper(topstack::Str in, topstack::Str out) {
    unsigned long long i = 0;
    while (i < in.size()) {
        char c = in[i];
        if (c >= 'a' && c <= 'z') { c = static_cast<char>(c - 32); }
        out += c;
        i++;
    }
}
int main(int n, char** v) {
    topstack::Str in = topstack::Str::keep(n > 1 ? v[1] : "hello"), out = topstack::Str::keep("");
    upper(in, out);
    std::printf("%.*s\n", int(out.size()), out.view().data());
    in.free(); out.free();
}
