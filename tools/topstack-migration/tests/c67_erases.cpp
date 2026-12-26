#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
struct Task { std::string name; int priority; bool done; };
class Todo {
    std::vector<Task> tasks;
public:
    void add(const std::string& n, int p) { tasks.push_back({n, p, false}); }
    void finish(const std::string& n) {
        for (Task& t : tasks) if (t.name == n) t.done = true;
    }
    int cleanup() {
        auto before = tasks.size();
        tasks.erase(std::remove_if(tasks.begin(), tasks.end(), [](const Task& t) { return t.done; }), tasks.end());
        return static_cast<int>(before - tasks.size());
    }
    void show() const {
        for (const auto& t : tasks) std::cout << t.name << ":" << t.priority << " ";
        std::cout << std::endl;
    }
};
int main() {
    std::vector<int> v{1, 2, 3, 2, 5, 2};
    v.erase(std::remove(v.begin(), v.end(), 2), v.end());
    int limit = 4, sum = 0;
    v.erase(std::remove_if(v.begin(), v.end(), [limit](int x) { return x > limit; }), v.end());
    std::for_each(v.begin(), v.end(), [&](int x) { sum += x; });
    std::cout << v.size() << " " << sum << std::endl;
    Todo t;
    t.add("wash", 2);
    t.add("cook", 1);
    t.add("read", 5);
    t.finish("cook");
    std::cout << t.cleanup() << std::endl;
    t.show();
}
