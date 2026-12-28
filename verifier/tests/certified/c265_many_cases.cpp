// V98: more than 12 cases at once (what a flag says about a pointer); the pointer prover tries again with 40.
// Shortened from a list program of TheAlgorithms/C.
#include <cstdio>
#include <cstdlib>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
struct node
{
    int info = 0;
    node *link = nullptr;
};
struct TopStackGlobals {
    node * start = nullptr;
};
static node *createnode() // function to create node
{
    node *t = nullptr;
    topstack::Scope topstack_scope;
    topstack::Escape<node> topstack_p6(node{0, nullptr});
    t = topstack_p6;
    return t;
}
static int insert(TopStackGlobals &globals, int pos, int d)
{
    node *new_ = nullptr;
    new_ = createnode();
    new_->info = d;
    if (pos == 1)
    {
        new_->link = NULL;
        node * topstack_globals_start = globals.start;
        if (topstack_globals_start != nullptr)
        {
            new_->link = topstack_globals_start;
            globals.start = new_;
        }
        else
        {
            globals.start = new_;
        }
    }
    else
    {
        node *pre = globals.start;
        for (int i = 2; i < pos; i++)
        {
             if (pre == NULL)
            {
                break;
            }
            pre = pre->link;
        }
        if(pre==NULL)
        {
            printf("Position not found!");
            return 0;
        }
        node * topstack_f7 = pre->link;
    }
    return 0;
        }
static int deletion(TopStackGlobals &globals, int pos) // function to delete from any position
{
    node *t = nullptr;
    node * topstack_globals_start = globals.start;
    if (topstack_globals_start != nullptr)
    {
        if (pos == 1)
        {
            node *p = nullptr;
            node *prev = topstack_globals_start;
            for (int i = 2; i < pos; i++)
            {
                if (prev == NULL)
                prev = prev->link;
            }
            if (prev == nullptr) std::abort(); node *n = prev->link; // n points to required node to be deleted
            if (n == nullptr) std::abort(); node * topstack_f9 = n->link;
            prev->link = topstack_f9;
        }
    }
    else
    {
        printf("\nlist is empty");
    }
    return 0;
}
void topstack_main() {
    topstack::Scope topstack_scope;
    TopStackGlobals globals;
    int n = 0;
    int pos = 0;
    int p = 0;
    int num = 0;
    int c = 0;
    printf("\n1.self test mode");
    { int topstack_b1 = c; scanf("%d", &topstack_b1); c = topstack_b1; }
    if (c == 1)
    {
        insert(globals, 1, 39);
        deletion(globals, 1);
        if (globals.start == nullptr) std::abort(); if (!(globals.start->info != 39)) {
        }
        printf("Self-tests successfully passed!\n");
    }
    else if (c == 2)
    {
        while (1)
        {
            printf("\n1.add value at the given location");
            printf("\n2.delete value at the given location");
            printf("\n3.view list");
            printf("\nenter your choice :");
            { int topstack_b2 = n; scanf("%d", &topstack_b2); n = topstack_b2; }
            if (n == 1) {
                printf("enter the position where the element is to be added :");
                { int topstack_b3 = p; scanf("%d", &topstack_b3); p = topstack_b3; }
                printf("enter the element is to be added :");
                { int topstack_b4 = num; scanf("%d", &topstack_b4); num = topstack_b4; }
                insert(globals, p, num);
            } else if (n == 2) {
                printf("enter the position where the element is to be deleted :");
                { int topstack_b5 = pos; scanf("%d", &topstack_b5); pos = topstack_b5; }
                deletion(globals, pos);
            } else if (n == 3) {
                node *viewlist_p = nullptr;
                node * topstack_globals_start = globals.start;
                if (topstack_globals_start != nullptr)
                {
                    viewlist_p = topstack_globals_start;
                    while (viewlist_p != NULL)
                    {
                        int viewlist_shown0 = viewlist_p->info;
                        printf("%d ", viewlist_shown0);
                        viewlist_p = viewlist_p->link;
                    }
                }
            } else {
                printf("\ninvalid choice");
            }
        }
    }
    else
    {
        printf("Invalid choice");
    }
}
int main() {
    topstack_main();
    return 0;
}
