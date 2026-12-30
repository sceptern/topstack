// V102: smart pointers to a class family: constructors with texts, *p handed on
#include <iostream>
#include <memory>
#include <string>
#include <vector>
class Animal { protected: std::string name; int age; public: Animal(std::string n, int a) : name(n), age(a) {} virtual ~Animal() = default; virtual std::string speak() const = 0; virtual int legs() const { return 4; } std::string who() const { return name + ":" + std::to_string(age); } virtual void grow(int n) { age += n; } };
class Dog : public Animal { public: explicit Dog(std::string n) : Animal(n, 3) {} std::string speak() const override { return "woof"; } };
class Bird : public Animal { int sings = 0; public: Bird(std::string n, int s) : Animal(std::move(n), 1), sings(s) {} std::string speak() const override { std::string t; for (int i = 0; i < sings; i++) t += "la"; return t; } int legs() const override { return 2; } void grow(int n) override { age += 2 * n; sings++; } };
struct Noisy { int k; explicit Noisy(int k) : k(k) {} ~Noisy() { std::cout << "end " << k << "\n"; } };
static void tell(const Animal& a) { std::cout << a.who() << " " << a.speak() << " " << a.legs() << "\n"; }
static std::unique_ptr<Animal> make(int i) { if (i % 2) return std::make_unique<Dog>("d" + std::to_string(i)); return std::make_unique<Bird>("b", i); }
int main() {
    std::vector<std::unique_ptr<Animal>> zoo; for (int i = 0; i < 4; i++) zoo.push_back(make(i)); zoo.emplace_back(new Dog("rex")); for (auto& a : zoo) a->grow(2); for (const auto& a : zoo) tell(*a);
    int legs = 0; for (size_t i = 0; i < zoo.size(); i++) legs += zoo[i]->legs(); std::cout << legs << "\n"; std::shared_ptr<Animal> s = std::make_shared<Bird>("s", 1); auto t = s; t->grow(1); tell(*s);
}
