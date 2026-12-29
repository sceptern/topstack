// V100: a width stays with what it pads, `static` stays, prints without braces, values worked out before a buffer changes
#include <algorithm>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <string>
#include <vector>

namespace s5 {
static std::string f(int a){ std::string r; if (a<0) r="-"; r += std::to_string(std::abs(a)); return r; } static std::string g(int a,int b){ return "(" + f(a) + (b<0?" - ":" + ") + f(std::abs(b)) + "i)"; } static void run(){ int k=0; for(int i=-3;i<4;i++) for(int j=-2;j<3;j++){ std::cout << std::setw(9) << g(i,j) << (++k%5==0?"\n":" "); } }
}

namespace j1 {
static std::uint64_t f(std::uint64_t n){ static std::uint64_t a=1, b=1; if (n<=2) return b; if (n>=13) return 0; std::uint64_t t=a; a=b; b+=t; return b; } static void run(){ for(int i=1;i<9;i++) std::cout << f(i) << " "; std::cout << "\n"; }
}

namespace k1 {
static int cnt=0; static std::string f(int i){ cnt++; std::cout << "f"; return std::to_string(i); } static void put(int n){ static const int v[]={5,4,1}; static const char* s[]={"V","IV","I"}; for(int i=0;i<3;i++) while(n>=v[i]){ std::cout << s[i]; n-=v[i]; } } static int g(int i){ put(i); return i; } static void run(){ for(int i=0;i<3;i++) std::cout << i << "=" << f(i) << "\n"; if (cnt>1) std::cout << "a" << f(9) << cnt << "\n"; else std::cout << "b" << f(8) << "\n"; int i=0; while(i<2) std::cout << i << ":" << g(i++) << ";"; do std::cout << "x" << g(3) << std::endl; while(cnt<0); std::cout << std::endl; }
}

namespace a1 {
static void p(const std::vector<int>& v){ for(int x: v) std::cout << x << " "; std::cout << "\n"; } static void run(){ std::vector<int> v={3,1,2}, w; v.assign(3,(int)v.size()+1); p(v); v[0]=7; v.assign(v.size(), v[0]); p(v); v[1]=9; v.resize(6, v[1]); p(v); v.resize(v.size()+2); p(v); v=v; p(v); v={v[1],v[0]}; p(v); w=v; w.push_back(w[0]); p(w); std::vector<int> z(w.size(), w[1]); z.resize(z.size()-1); p(z); z.insert(z.begin(), z.size()); p(z); }
}
int main() {
    s5::run();
    j1::run();
    k1::run();
    a1::run();
}
