// A file of a project: geo.h says what the other files call, so those names and types stay, and what another file makes or deletes keeps plain new and delete.
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
// ╭──────────────────────────────────────────────────────────────────────────────────────────╮ bytes that are parts of a letter, where geo.h has its class
#include "geo.h"
#include <cstdio>
#include <memory>
#include <iostream>
namespace geo {
std::vector<int> history;
namespace {
struct Square : Shape { double a; explicit Square(double x) : a(x) {} double area() const override { return a * a; } };
int sum(std::vector<int> v) { int s = 0; for (int x : v) s += x; return s; }
std::vector<int> upto(int n) { std::vector<int> r; for (int i = 0; i < n; i++) r.push_back(i); return r; }
void twice(int* n) { *n = *n * 2; }
std::string line(int n) { std::string s; for (int i = 0; i < n; i++) s += "─"; return s; }
struct Cell { int v; Cell* next; };
int cells(int n) { Cell* head = nullptr; for (int i = 0; i < n; i++) { Cell* c = new Cell{i, head}; head = c; } int s = 0; while (head) { Cell* g = head; head = head->next; s += g->v; delete g; } return s; }
}
/* ╭──╮ boxes ╰──╯ */
Canvas::Canvas(int w, int h) : w_(w), h_(h) { Add(new Square(w)); }
Canvas::~Canvas() { for (Shape* s : shapes_) delete s; }
void Canvas::Add(Shape* s) { shapes_.push_back(s); history.push_back(1); }
double Canvas::Total() const { double t = 0; for (const Shape* s : shapes_) t += s->area(); return t; }
std::vector<std::string> Canvas::Names(std::vector<int> which) const { std::vector<std::string> r; for (int i : which) r.push_back(shapes_[i]->name + "│"); return r; }
void Canvas::Draw(std::string title, int* width) {
    struct Impl { int a = 3; int b = 4; int get() { return a * b; } };
    Impl* i = new Impl(); *width = i->get() + w_; delete i;
    std::cout << "╭" << line(4) << title << "\n";
}
Log* MakeLog(int n) { Log* l = new Log; l->lines = n; return l; }
void FreeLog(Log* l) { delete l; }
int Words(const std::string& text, std::vector<std::string>* out) { std::string w; for (char c : text) { if (c == ' ') { out->push_back(w); w = ""; } else w += c; } out->push_back(w); return (int)out->size(); }
bool Even(int& n) { int k = sum(upto(n)); twice(&k); n = k + cells(4); return n % 2 == 0; }
}
