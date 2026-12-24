/* A C program from before prototypes: K&R definitions, `new` as a name, its own malloc
 * declaration, nodes made by malloc, a build switch, and settings read by a helper of main.
 * It does not compile as C++; check.sh builds the original as C. */
#include <stdio.h>
#define SERIAL 1
#ifdef SERIAL
int depth;
#else
extern int __depth;
#endif
extern void *malloc(unsigned long);
extern int atoi(const char *);
extern int depth;
typedef enum { red, green, blue } Color;
typedef struct tree {
    int val;
    Color color;
    struct tree *left, *right;
} tree_t, *Tree;

int settings(argc, argv)
int argc;
char *argv[];
{
#ifdef SERIAL
    if (argc > 1) depth = atoi(argv[1]); else depth = 6;
#else
    __depth = 1;
#endif
    return depth / 2;
}

int unused(int x) { return x + 1; }

Tree build(level, seed)
int level, seed;
{
    if (level == 0) return 0;
    else {
        struct tree *new, *right, *left;
        new = (struct tree *) malloc(sizeof(tree_t));
        left = build(level - 1, seed * 3 % 101);
        right = build(level - 1, seed * 7 % 103);
        new->val = (seed ^ (1 << level)) & 63;
        switch (seed % 3) {
        case 0: new->color = red; break;
        case 1: new->color = green; break;
        default: new->color = blue;
        }
        new->left = (struct tree *) left;
        new->right = (struct tree *) right;
        return new;
    }
}

total(Tree t)
{
    if (t == NULL) return 0;
    else {
        int l, r;
        l = total(t->left);
        r = total(t->right);
        return l + r + t->val + (t->color == blue) * 2;
    }
}

int main(int argc, char *argv[])
{
    Tree root;
    int half, sum;
    half = settings(argc, argv);
    root = build(depth, 5);
    { int i; for (i = 0; i < 3; ++i) sum = total(root); }
    printf("%d %d\n", half, sum);
    return 0;
}
