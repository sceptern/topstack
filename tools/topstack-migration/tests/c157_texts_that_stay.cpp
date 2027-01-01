// Texts that leave the function or the loop that makes them: none of these may get a Scope around the text.
#include <iostream>
#include <map>
#include <string>
#include <vector>

struct Person { std::string name; int age = 0; };
struct Box { Person* who = nullptr; int n = 0; };

std::string last;
std::vector<std::string> log_lines;
Person boss;

void note(int n) { std::string t = "n" + std::to_string(n); last = t; }
void add_line(int n) { std::string t = "line " + std::to_string(n); log_lines.push_back(t); }
void set_out(int n, std::string& out) { std::string t = std::to_string(n * 7); out = t; }
void grow_out(int n, std::string& out) { out += std::to_string(n); }
void rename_boss(int n) { boss.name = "boss" + std::to_string(n); boss.age = n; }
void rename_it(Person& p, int n) { std::string t = "p" + std::to_string(n); p.name = t; }
void through(Box b, int n) { std::string t = "q" + std::to_string(n); b.who->name = t; }
int nested(int n) { std::string t = std::to_string(n); note(n + 1); return static_cast<int>(t.size()); }
std::string name_of(int n) { std::string t = "name" + std::to_string(n); return t; }
int count_only(std::string s, int n) { s += std::to_string(n); return static_cast<int>(s.size()); }
Person make_person(int n) { Person p; p.name = "made" + std::to_string(n); p.age = n; return p; }

class Diary {
public:
    void write(int n) { std::string t = "day " + std::to_string(n); text_ = t; count_++; }
    void more(int n) { text_ += "," + std::to_string(n); }
    int length() const { std::string t = text_ + "."; return static_cast<int>(t.size()); }
    const std::string& text() const { return text_; }
private:
    std::string text_;
    int count_ = 0;
};

int main() {
    std::string kept, joined, longest;
    std::vector<std::string> all;
    std::map<std::string, int> counts;
    std::vector<Person> people;
    Person p;
    Diary d;
    for (int i = 0; i < 5; i++) {
        std::string t = "t" + std::to_string(i);
        kept = t;
        joined += t;
        all.push_back(t + "!");
        counts[t]++;
        note(i); add_line(i);
        if (t.size() >= longest.size()) longest = t;
    }
    for (int i = 0; i < 3; i++) { std::string u = name_of(i); Person q; q.name = u; q.age = i; people.push_back(q); }
    for (int i = 0; i < 4; i++) { std::string out; set_out(i, out); grow_out(i, out); std::cout << out << " "; }
    std::cout << "\n" << kept << " " << joined << " " << longest << " " << last << "\n";
    std::string e, f;
    grow_out(5, e); set_out(6, f);
    rename_boss(3); rename_it(p, 4);
    std::cout << e << " " << f << " " << boss.name << " " << boss.age << " " << p.name << "\n";
    Box b; b.who = &p; through(b, 9);
    std::cout << p.name << " " << nested(41) << " " << last << "\n";
    std::string base = "abc";
    int k = count_only(base, 55);
    std::cout << base << " " << k << " " << make_person(8).name << "\n";
    d.write(1); d.more(2);
    std::cout << d.text() << " " << d.length() << "\n";
    for (const std::string& s : all) std::cout << s << " ";
    for (const std::string& s : log_lines) std::cout << s << ";";
    for (const Person& q : people) std::cout << q.name << q.age << " ";
    for (const auto& [s, n] : counts) std::cout << s << "=" << n << " ";
    std::cout << "\n";
    std::string line;
    for (int i = 0; i < 6; i++) { if (i % 2 == 0) line = ""; line += static_cast<char>('a' + i); std::string shown = line + "|"; std::cout << shown; }
    std::cout << line << "\n";
    return 0;
}
