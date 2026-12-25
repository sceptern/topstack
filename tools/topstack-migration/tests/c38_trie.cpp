// V78: a table of child pointers in each node
#include <iostream>
#include <string>
#include <vector>
using namespace std;
const int N = 26;
class Node { public: Node* next[N]; bool isEnd; Node() { isEnd = false; for (int i = 0; i < N; ++i) next[i] = NULL; } };
class Trie { private: Node* root; public: Trie() { root = new Node(); }
  void insert(string w) { Node* c = root; for (int i = 0; i < w.length(); i++) { int k = w[i] - 'a'; if (c->next[k] == NULL) c->next[k] = new Node(); c = c->next[k]; } c->isEnd = true; }
  bool search(string w) { Node* c = root; for (int i = 0; i < w.length(); i++) { int k = w[i] - 'a'; if (c->next[k] == NULL) return false; c = c->next[k]; } return c->isEnd; }
  int count(Node* n) { int t = 1; for (int i = 0; i < N; i++) if (n->next[i]) t += count(n->next[i]); return t; } int size() { return count(root); }
  bool startsWith(string p) { Node* c = root; for (char ch : p) { int k = ch - 'a'; if (!c->next[k]) return false; c = c->next[k]; } return true; } };
int main() { Trie t; vector<string> w = {"apple", "app", "bat"}; for (auto s : w) t.insert(s); cout << t.search("app") << t.search("appl") << t.startsWith("ba") << " " << t.size() << endl; }
