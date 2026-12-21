// Maps of numbers that are never iterated: counting, lookups, updates and erasure.
#include <iostream>
#include <map>
#include <unordered_map>
using namespace std;

void count_digits(unordered_map<int, int>& counts, int n) {
    while (n > 0) {
        counts[n % 10]++;
        n = n / 10;
    }
}

int main() {
    unordered_map<int, int> counts;
    count_digits(counts, 122333);
    count_digits(counts, 4444);
    cout << "threes: " << counts[3] << ", fours: " << counts[4] << "\n";
    if (counts.count(7)) cout << "has 7\n";
    else cout << "no 7\n";
    counts.erase(2);
    if (counts.find(2) == counts.end()) cout << "2 erased\n";
    cout << "distinct: " << counts.size() << "\n";

    map<int, long long> squares;
    for (int i = 1; i <= 5; i++) squares[i] = (long long)i * i;
    squares[3] += 100;
    squares[9] = squares[2] + squares[3];
    cout << squares[3] << " " << squares[9] << " " << squares.size() << "\n";
    squares.clear();
    cout << (squares.empty() ? "empty" : "not empty") << "\n";
    return 0;
}
