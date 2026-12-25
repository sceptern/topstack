// V78: C strings in char arrays: strlen, strcpy, strcmp, strcat, puts, printf
#include <stdio.h>
#include <string.h>
#include <ctype.h>
int vowels(const char *s) { int n = 0; for (int i = 0; s[i] != '\0'; i++) { char c = tolower(s[i]); if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u') n++; } return n; }
void caesar(char *s, int k) { int n = strlen(s); for (int i = 0; i < n; i++) { if (s[i] >= 'a' && s[i] <= 'z') s[i] = (s[i] - 'a' + k) % 26 + 'a'; } }
int main(void) { char msg[50] = "hello world"; char t[50]; strcpy(t, msg); caesar(t, 3); printf("%s -> %s\n", msg, t); printf("%d\n", vowels(msg)); printf("%d\n", vowels("Umbrella")); if (strcmp(t, msg) == 0) printf("same\n"); else printf("differ\n"); strcat(t, "!!"); puts(t); return 0; }
