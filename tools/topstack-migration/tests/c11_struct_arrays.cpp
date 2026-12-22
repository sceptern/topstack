// V66: vectors and new[] arrays of plain structs and pairs: whole elements copied, stored, swapped,
// sorted (pairs) and ranged over.
#include <algorithm>
#include <cstdio>
#include <utility>
#include <vector>

struct Point {
    int x;
    int y;
};

static long area2(const std::vector<Point>& ps) {
    long s = 0;
    for (size_t i = 0; i < ps.size(); i++) {
        Point a = ps[i];
        Point b = ps[(i + 1) % ps.size()];
        s += (long)a.x * b.y - (long)b.x * a.y;
    }
    return s < 0 ? -s : s;
}

// fewest swaps that sort the array: counts the cycles of the permutation
static int min_swaps(int arr[], int n) {
    std::pair<int, int>* pos = new std::pair<int, int>[n];
    for (int i = 0; i < n; i++) {
        pos[i].first = arr[i];
        pos[i].second = i;
    }
    std::sort(pos, pos + n);
    std::vector<bool> seen(n, false);
    int ans = 0;
    for (int i = 0; i < n; i++) {
        if (seen[i] || pos[i].second == i) continue;
        int len = 0, j = i;
        while (!seen[j]) {
            seen[j] = true;
            j = pos[j].second;
            if (j < 0 || j >= n) break;            // read from memory, so its author tests it
            len++;
        }
        if (len > 0) ans += len - 1;
    }
    delete[] pos;
    return ans;
}

int main() {
    std::vector<Point> ps;
    ps.push_back({0, 0});
    ps.push_back(Point{4, 0});
    Point last{4, 3};
    ps.push_back(last);
    ps.push_back({0, 3});
    printf("%ld\n", area2(ps));
    std::swap(ps[0], ps[2]);
    ps[1] = {7, 7};
    for (const Point& p : ps) printf("(%d,%d) ", p.x, p.y);
    int a[] = {6, 7, 8, 1, 2, 3, 9, 12};
    printf("\n%d\n", min_swaps(a, 8));
    return 0;
}
