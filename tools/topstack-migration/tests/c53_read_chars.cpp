// V78: characters, words and lines from std::cin, with std::cin's own state
#include <iostream>
#include <string>
struct node { int val; node* left; node* right; };
std::string shape(node* n) { if (!n) return ""; if (!n->left && !n->right) return std::to_string(n->val); return std::to_string(n->val) + "(" + shape(n->left) + ")(" + shape(n->right) + ")"; }
int main() {
    int n = 0; char ch = '-', op; std::string word = "none";
    std::cin >> n; std::cin >> ch; std::cin >> op; std::cin >> word;
    if (ch == 'l') std::cin >> ch;
    if (!std::cin) std::cout << "bad\n";
    node* r = new node{n, nullptr, nullptr}; r->left = new node{2, nullptr, nullptr}; r->right = new node{3, nullptr, nullptr};
    std::cout << shape(r) << " " << ch << " " << word << "\n";
    delete r->left; delete r->right; delete r;
}
