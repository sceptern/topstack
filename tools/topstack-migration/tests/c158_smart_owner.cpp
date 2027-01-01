// V105: a pointer that reaches a std smart pointer that stays: the smart pointer calls plain delete, so no new or delete of that class (or its family) may change.
#include <cstdio>
#include <map>
#include <memory>
#include <string>
#include <vector>
struct Log { int n = 4; std::string name = "log"; };
struct Shape { int id = 0; virtual ~Shape() { std::printf("~%d ", id); } virtual int size() const { return id; } };
struct Box : Shape { Box(int i) { id = i; } int size() const override { return id * 2; } };
struct Plain { int v; Plain* next; };
std::unique_ptr<Log> give(Log* l) { return std::unique_ptr<Log>(l); }
int main() {
    Log* l = new Log(); l->n = 7; std::unique_ptr<Log> u = give(l); std::printf("%d %s\n", u->n, u->name.c_str());
    Log* other = new Log(); u.reset(other); Log* back = u.release(); std::printf("%d\n", back->n); delete back;
    std::map<int, std::shared_ptr<Shape>> shapes; Shape* b = new Box(3); shapes.emplace(1, std::shared_ptr<Shape>(b));
    bool big = shapes.size() > 0; std::unique_ptr<Shape> c(big ? new Box(5) : nullptr); Shape* d = new Box(6); std::printf("%d %d %d\n", shapes[1]->size(), c->size(), d->size()); delete d;
    Plain* head = nullptr; for (int i = 0; i < 4; i++) head = new Plain{i, head};
    int s = 0; while (head) { Plain* p = head; head = head->next; s += p->v; delete p; } std::printf("%d\n", s);
}
