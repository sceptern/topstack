#pragma once
#include <string>
#include <vector>
namespace geo {
struct Shape { virtual ~Shape() = default; virtual double area() const = 0; std::string name; };
class Canvas {
public:
    Canvas(int w, int h);
    ~Canvas();
    void Add(Shape* s);
    double Total() const;
    std::vector<std::string> Names(std::vector<int> which) const;
    void Draw(std::string title, int* width);
private:
    std::vector<Shape*> shapes_;
    int w_, h_;
};
struct Log { int lines = 0; };
Log* MakeLog(int n);
void FreeLog(Log* l);
int Words(const std::string& text, std::vector<std::string>* out);
bool Even(int& n);
extern std::vector<int> history;
}
