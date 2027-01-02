// V106: text that is not a std::string value: a wide string keeps its characters whole, and text behind a pointer grows, not the pointer.
#include <cstdio>
#include <string>
#include <map>
#include <vector>
#include <algorithm>
static std::wstring wide(const std::string& s) {
    std::wstring out;
    for (std::size_t i = 0; i < s.size(); i++) {
        int code = 0x400 + s[i];
        out.push_back(code);
    }
    out.append(2, 0x2026);
    out += L'!';
    return out;
}
static std::u32string points(int n) {
    std::u32string r;
    for (int i = 0; i < n; i++) r.push_back(0x1F600 + i);
    return r;
}
static void quote(const std::string& in, std::string* result) {
    const char slash = '\\';
    std::size_t count = 0;
    result->push_back('"');
    for (std::size_t i = 0; i < in.size(); i++) {
        if (in[i] == '\\') { ++count; }
        else if (in[i] == '"') {
            result->append(count + 1, slash);
            count = 0;
        } else count = 0;
        result->push_back(in[i]);
    }
    result->append(count, slash);
    result->append(in, 0, 2);
    *result += '"';
}
struct Out { std::string text; std::string* more; };
static void fill(Out& o, Out* p) {
    o.more->append(3, 'x');
    p->text.append(2, 'y');
    o.more->push_back('z');
}
static int wide_sum(const std::wstring& w) {
    int n = 0;
    for (wchar_t c : w) n += static_cast<int>(c);
    for (const auto& c : w.substr(1)) n += static_cast<int>(c) % 7;
    return n;
}
static std::wstring line(int n, wchar_t c) { return std::wstring(n, c); }
struct Cell { std::wstring name; std::u16string code; int n = 0; };
static void more_kinds(int k) {
    std::wstring bar(k, L'\u2500');
    bar += std::to_wstring(k);
    bar = bar + L"ab\u0416";
    std::u16string h = u"\u0416x";
    h += static_cast<char16_t>(0x417 + k);
    std::vector<std::wstring> rows;
    rows.push_back(bar);
    rows.push_back(line(k, L'\u2026'));
    rows.emplace_back(2, L'\u0100');
    std::sort(rows.begin(), rows.end());
    int n = 0;
    for (const std::wstring& r : rows) n += wide_sum(r);
    std::map<std::wstring, int> seen;
    for (std::size_t i = 0; i < rows.size(); i++) seen[rows[i]] += static_cast<int>(rows[i].size());
    for (const auto& e : seen) n += e.second * static_cast<int>(e.first[0]);
    Cell c{bar, h, 1};
    c.name.push_back(0x3b1);
    c.code.append(2, u'\u0444');
    c.name[0] = L'\u2501';
    if (c.name.find(L'\u0416') != std::wstring::npos) n++;
    if (bar.empty() || bar == rows[0]) n += 2;
    std::printf("%d %d %d %d\n", n, static_cast<int>(c.name.back()), static_cast<int>(c.code[2]), static_cast<int>(c.name[0]));
}
static void pointers(int k) {
    std::string a = "one", b = "two";
    std::vector<std::string*> all;
    all.push_back(&a);
    all.push_back(&b);
    for (std::string* p : all) p->push_back('!');
    for (std::size_t i = 0; i < all.size(); i++) {
        for (char c : *all[i]) if (c == 'o') k++;
        *all[i] += "?";
        all[i]->append("xy", 1);
    }
    std::string* q = k > 2 ? &a : &b;
    q->append(k, '.');
    (*q).push_back('#');
    q->insert(0, "<");
    if (q->find('#') != std::string::npos) k += static_cast<int>(q->size());
    q = all.back();
    q->pop_back();
    std::printf("%s %s %d\n", a.c_str(), b.c_str(), k);
}
int main() {
    more_kinds(3);
    pointers(1);
    std::wstring w = wide("abc");
    for (std::size_t i = 0; i < w.size(); i++) std::printf("%d ", static_cast<int>(w[i]));
    std::u32string u = points(3);
    for (std::size_t i = 0; i < u.size(); i++) std::printf("%u ", static_cast<unsigned>(u[i]));
    std::string r;
    quote("a\\\"b\\\\", &r);
    std::printf("%s %d\n", r.c_str(), static_cast<int>(r.size()));
    std::string other;
    Out o;
    o.more = &other;
    fill(o, &o);
    std::printf("%s %s\n", o.text.c_str(), other.c_str());
}
