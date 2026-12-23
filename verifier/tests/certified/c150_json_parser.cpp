// After jute (https://github.com/amir-s/jute), a JSON parser. By amir-s, MIT License.
// The same logic on TopStack, with tests at the reads that ran past the end on malformed input
// (json_parse) and at the one-past reads a std::string allows (next_whitespace).
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/heap_pool.hpp>
#include <topstack/stack.hpp>
#include <topstack/str.hpp>

constexpr int JSTRING = 0;
constexpr int JOBJECT = 1;
constexpr int JARRAY = 2;
constexpr int JBOOLEAN = 3;
constexpr int JNUMBER = 4;
constexpr int JNULL = 5;
constexpr int JUNKNOWN = 6;

constexpr int UNKNOWN = 0;
constexpr int STRING = 1;
constexpr int NUMBER = 2;
constexpr int CROUSH_OPEN = 3;
constexpr int CROUSH_CLOSE = 4;
constexpr int BRACKET_OPEN = 5;
constexpr int BRACKET_CLOSE = 6;
constexpr int COMMA = 7;
constexpr int COLON = 8;
constexpr int BOOLEAN = 9;
constexpr int NUL = 10;

struct token {
    topstack::Str value;
    int type = 0;
};
struct jValue {
    topstack::Str key;
    topstack::Str svalue;
    int type = 6;
    jValue* first = nullptr;
    jValue* last = nullptr;
    jValue* next = nullptr;
};

static bool is_whitespace(char c) { return c == ' ' || (c >= '\t' && c <= '\r'); }

static int next_whitespace(topstack::Str source, int i) {
    while (i < static_cast<int>(source.size())) {
        if (source[i] == '"') {
            i++;
            while (i < static_cast<int>(source.size()) && (source[i] != '"' || source[i - 1] == '\\')) { i++; }
        }
        if (i < static_cast<int>(source.size()) && source[i] == '\'') {
            i++;
            while (i < static_cast<int>(source.size()) && (source[i] != '\'' || source[i - 1] == '\\')) { i++; }
        }
        if (i >= static_cast<int>(source.size())) { break; }
        char c = source[i];
        if (is_whitespace(c)) { return i; }
        i++;
    }
    return static_cast<int>(source.size());
}

static int skip_whitespaces(topstack::Str source, int i) {
    while (i < static_cast<int>(source.size())) {
        char c = source[i];
        if (!is_whitespace(c)) { return i; }
        i++;
    }
    return -1;
}

static bool put(topstack::GrowBuf<token>& tokens, topstack::Str value, int type) {
    if (!tokens.push(token{value, type})) return false;
    return true;
}

static bool tokenize(topstack::Str source, topstack::GrowBuf<token>& tokens) {
    int index = skip_whitespaces(source, 0);
    while (index >= 0) {
        int next = next_whitespace(source, index);
        topstack::Str str = source.substr(index, next - index);
        unsigned long long k = 0;
        while (k < str.size()) {
            char c = str[k];
            if (c == '"' || c == '\'') {
                unsigned long long e = k + 1;
                while (e < str.size() && (str[e] != c || str[e - 1] == '\\')) { e++; }
                if (!put(tokens, str.substr(k + 1, e - k - 1), STRING)) return false;
                k = e + 1;
                continue;
            }
            int single = UNKNOWN;
            if (c == ',') { single = COMMA; }
            if (c == '{') { single = CROUSH_OPEN; }
            if (c == '}') { single = CROUSH_CLOSE; }
            if (c == '[') { single = BRACKET_OPEN; }
            if (c == ']') { single = BRACKET_CLOSE; }
            if (c == ':') { single = COLON; }
            if (single != UNKNOWN) {
                if (!put(tokens, str.substr(k, 1), single)) return false;
                k++;
                continue;
            }
            if (c == 't' && k + 3 < str.size() && str.substr(k, 4) == "true") {
                if (!put(tokens, "true", BOOLEAN)) return false;
                k += 4;
                continue;
            }
            if (c == 'f' && k + 4 < str.size() && str.substr(k, 5) == "false") {
                if (!put(tokens, "false", BOOLEAN)) return false;
                k += 5;
                continue;
            }
            if (c == 'n' && k + 3 < str.size() && str.substr(k, 4) == "null") {
                if (!put(tokens, "null", NUL)) return false;
                k += 4;
                continue;
            }
            if (c == '-' || (c >= '0' && c <= '9')) {
                unsigned long long stop = k;
                if (c == '-') { stop++; }
                while (stop < str.size() && ((str[stop] >= '0' && str[stop] <= '9') || str[stop] == '.')) { stop++; }
                if (!put(tokens, str.substr(k, stop - k), NUMBER)) return false;
                k = stop;
                continue;
            }
            if (!put(tokens, str.substr(k), UNKNOWN)) return false;
            k = str.size();
        }
        index = skip_whitespaces(source, next);
    }
    return true;
}

static jValue* make_value(int type, topstack::Str svalue) {
    jValue* n = topstack::heap_new<jValue>(jValue{topstack::Str(), svalue, type, nullptr, nullptr, nullptr});
    return n;
}
static void add(jValue* parent, jValue* child) {
    if (parent == nullptr || child == nullptr) { return; }
    jValue* last = parent->last;
    if (last == nullptr) { parent->first = child; } else { last->next = child; }
    parent->last = child;
}

// Reads the value at v[pos] and moves pos past it.
static jValue* json_parse(topstack::GrowBuf<token>& v, int& pos) {
    if (pos < 0 || pos >= static_cast<int>(v.size())) { return make_value(JUNKNOWN, ""); }
    int type = v[pos].type;
    if (type == CROUSH_OPEN) {
        jValue* current = make_value(JOBJECT, "");
        pos++;
        while (pos < v.size() && v[pos].type != CROUSH_CLOSE) {
            topstack::Str key = v[pos].value;
            pos += 2;
            jValue* vv = json_parse(v, pos);
            if (vv != nullptr) { vv->key = key; }
            add(current, vv);
            if (pos < v.size() && v[pos].type == COMMA) { pos++; }
        }
        pos++;
        return current;
    }
    if (type == BRACKET_OPEN) {
        jValue* list = make_value(JARRAY, "");
        pos++;
        while (pos < v.size() && v[pos].type != BRACKET_CLOSE) {
            jValue* item = json_parse(v, pos);
            add(list, item);
            if (pos < v.size() && v[pos].type == COMMA) { pos++; }
        }
        pos++;
        return list;
    }
    int kind = JUNKNOWN;
    if (type == NUMBER) { kind = JNUMBER; }
    if (type == STRING) { kind = JSTRING; }
    if (type == BOOLEAN) { kind = JBOOLEAN; }
    if (type == NUL) { kind = JNULL; }
    topstack::Str text = v[pos].value;
    pos++;
    return make_value(kind, text);
}

static void makesp(int d, topstack::Str s) {
    int k = 0;
    while (k < d) { s += "  "; k++; }
}

static void to_string_d(jValue* p, int d, topstack::Str s) {
    if (p == nullptr) { return; }
    int type = p->type;
    if (type == JSTRING) { s += "\""; s += p->svalue; s += "\""; }
    if (type == JNUMBER || type == JBOOLEAN) { s += p->svalue; }
    if (type == JNULL) { s += "null"; }
    if (type == JUNKNOWN) { s += "##"; }
    if (type == JOBJECT || type == JARRAY) {
        if (type == JOBJECT) { s += "{\n"; } else { s += "["; }
        jValue* c = p->first;
        bool more = c != nullptr;
        while (more) {
            if (c != nullptr) {
                if (type == JOBJECT) { makesp(d, s); s += "\""; s += c->key; s += "\": "; }
                to_string_d(c, d + 1, s);
            }
            if (c != nullptr) { c = c->next; }
            more = c != nullptr;
            if (type == JOBJECT) { if (more) { s += ","; } s += "\n"; }
            if (type == JARRAY && more) { s += ", "; }
        }
        if (type == JOBJECT) { makesp(d - 1, s); s += "}"; } else { s += "]"; }
    }
}

// Parses text and appends it, written out again, to out.
void parse(topstack::Str text, topstack::Str out) {
    topstack::Scope scope;
    topstack::GrowBuf<token> tokens;
    topstack::Str source = text + " ";
    if (!tokenize(source, tokens)) return;
    int pos = 0;
    jValue* v = json_parse(tokens, pos);
    to_string_d(v, 1, out);
}

int main(int argc, char** argv) {
    topstack::Str in = topstack::Str::keep(argc > 1 ? argv[1] : "{ \"name\": \"topstack\", \"tags\": [\"arena\", 12, -3.5], \"n\": { \"ok\": true, \"none\": null, \"l\": [ [1, 2], [], {} ] } }");
    topstack::Str out = topstack::Str::keep("");
    parse(in, out);
    out.write(stdout);
    std::puts("");
    return 0;
}
