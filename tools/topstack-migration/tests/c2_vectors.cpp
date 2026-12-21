#include <iostream>
#include <vector>
using namespace std;

struct TreeNode { int val; TreeNode* left; TreeNode* right; };

static void walk(TreeNode* t, vector<int>& out) {
    if (t == NULL) return;
    walk(t->left, out);
    out.push_back(t->val);
    walk(t->right, out);
}

static void show(const vector<int>& v) {
    for (int i = 0; i < v.size(); i++) cout << v[i] << " ";
    cout << endl;
}

int main() {
    TreeNode* a = new TreeNode; a->val = 2; a->left = NULL; a->right = NULL;
    TreeNode* b = new TreeNode; b->val = 1; b->left = NULL; b->right = NULL;
    TreeNode* r = new TreeNode; r->val = 5; r->left = a; r->right = b;
    vector<int> v;
    walk(r, v);
    show(v);
    return 0;
}
