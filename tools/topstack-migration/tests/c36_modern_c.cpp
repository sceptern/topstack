// V77: C (gnu23) whose types and names C++ reads differently.
#include <stdio.h>
#include <stdlib.h>
#define NAME "tokens"
#define COUNT(a) (int)(sizeof(a) / sizeof(*(a)))

typedef struct {
    enum { TOK_NUM, TOK_PLUS, TOK_END } kind;
    int value;
} Token;

typedef struct Acc Acc;
struct Acc { int sum; int seen; };

static enum status { ST_OK, ST_BAD } check(int kind, int value)
{
    if (kind == TOK_NUM && value < 0) return ST_BAD;
    return ST_OK;
}

static const char tag[4] = "four";

static bool step(int *restrict sum, int kind, int value)
{
    register int v = value;
    if (kind == TOK_END) return false;
    if (kind == TOK_NUM) *sum += v;
    return true;
}

int main(void)
{
    int n = 6;
    Token *ts = calloc(n, sizeof(*ts));
    if (!ts) return 1;
    for (int i = 0; i < n; i++) {
        Token t = {0};
        t.kind = i % 2 ? TOK_PLUS : TOK_NUM;
        t.value = i * 10;
        if (i == n - 1) t.kind = TOK_END;
        ts[i] = t;
    }
    Acc acc = {0};
    int sum = 0;
    for (int i = 0; i < n; i++) {
        if (check(ts[i].kind, ts[i].value) != ST_OK) break;
        if (!step(&sum, ts[i].kind, ts[i].value)) break;
        acc.seen++;
    }
    printf("sum "NAME" %d %d %c%c\n", sum, acc.seen + acc.sum, tag[0], tag[3]);
    free(ts);
    return 0;
}
