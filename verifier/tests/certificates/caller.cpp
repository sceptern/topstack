int provider(int);

int caller(int x) {
    return provider(x + 1) + 11;
}
