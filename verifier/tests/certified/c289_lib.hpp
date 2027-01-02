#ifndef C289_LIB_HPP
#define C289_LIB_HPP
// An export macro that asks about another macro by a name it puts together.
#define C289_IF_(test, yes, no) C289_IF_I_(C289_COMMA_(test), yes, no)
#define C289_COMMA_(x) C289_COMMA_I_(x)
#define C289_COMMA_I_(x) C289_COMMA_##x##_
#define C289_COMMA_1_ ,
#define C289_IF_I_(a, yes, no) C289_IF_II_(a yes, no, 0)
#define C289_IF_II_(a, b, ...) b
#define C289_EXPORT(part) C289_IF_(IS_C289_##part##_IMPL, __attribute__((visibility("default"))), )
#define C289_GETTER(name) inline int get_##name() { return 1; }
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
#endif
C289_GETTER(size)
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
class Window { public: int width = 0; };
#endif
