// V75: what earlier rewrites got wrong: a string with "///" in it, a vector at file scope that starts with
// elements, and a `const unsigned&` that is an element of the vector the function changes.
#include <iostream>
#include <string>
#include <vector>
std::vector<unsigned> totals(6, 2);
std::vector<int> grades(3);
void add(std::vector<unsigned>& v, const unsigned& x) { for (unsigned i = 0; i < v.size(); ++i) v[i] += x; }
int main() {
    std::string s = "a///b//!c /** d";   /// a comment
    std::cout << s << " " << s.size() << "\n";
    totals[1] = 5;
    add(totals, totals[1]);
    grades[2]++;
    for (unsigned t : totals) std::cout << t << " ";
    for (int g : grades) std::cout << g << " ";
    std::cout << std::endl;
    return 0;
}
