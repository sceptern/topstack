// topstack-scopes: finds where `topstack::Scope`s can go, so that memory allocated on
// topstack's stacks is freed as soon as nothing can reach it, and writes them in (--fix)
// or warns (without --fix).
//
//   topstack-scopes file.cpp -- -std=c++20 -Iinclude        # one file, flags after --
//   topstack-scopes -p build file.cpp [--fix]                # flags from compile_commands.json
//   topstack-scopes -p build --project [--fix] [files...]    # the whole project
//   set(CMAKE_CXX_CLANG_TIDY topstack-scopes)                # warnings in every CMake build
//
// --project reads every file in compile_commands.json, so a call into another file uses
// what that function does instead of blocking the Scope; the files named (all of them
// if none) are the ones reported on. --low-memory keeps one parsed file at a time
// (slower, same result). --explain says why a function gets no Scope.
//
// A function gets a Scope for a stack (at its start) when:
//   1. it leaves memory allocated on that stack, itself or through what it calls;
//   2. none of that memory can be reached after it returns: no pointer into it is
//      returned (directly, through a reference or pointer parameter, or inside a
//      struct), stored anywhere but its own locals or memory it allocated itself,
//      passed to a function that keeps it, captured by a lambda that does, thrown, or
//      turned into an integer; a pointer difference is an index into the memory, so it
//      counts as a pointer to it, also when stored in memory and read back;
//   3. nothing it calls is unknown: every function body in the project is read (the
//      standard library's templates too), calls through function pointers and virtual
//      calls are followed to every function or override they may reach, and
//      destructors of locals and temporaries count as calls.
// A loop body gets a Scope the same way, when nothing one iteration allocates outlives
// the iteration.
//
// topstack::heap_new: any open Scope, whatever stack it is for, owns what heap_new makes
// inside it and frees it at its brace. So a function or loop body that lets a heap_new
// object outlive it (returned, stored elsewhere, kept by a callee, as above) gets no
// Scope of any kind, and one whose heap_new objects all stay inside gets one plain
// `topstack::Scope scope;` that serves for them and for the plain stack. heap_delete
// changes nothing here: the object may still be reached through a copy. A
// topstack::Escape<T> is owned by the Scope outside the innermost one. The tool counts
// the function's own Scopes open at the Escape: with two or more, the owner is inside
// the function and nothing leaves it; with one, the owner is the caller's innermost
// Scope, so the object counts as heap memory the function hands its caller (callers can
// get a Scope like for any returned heap_new object); with none, the owner depends on
// Scopes the tool might add, so the function and its callers stay as they are. A loop
// body around the Escape never gets a Scope, since that would become the owner. A
// function that already opens a Scope gets no second one. The stack must be nameable where the Scope goes: the thread's plain
// stack, a Stack& or Stack* parameter, or a global. Anything the tool can't follow
// counts as escaping, so it can miss a Scope that would be fine, but shouldn't add one
// that isn't.
//
// What it assumes, as a compiler does: the program has no undefined behaviour (no
// pointers smuggled through unions or out-of-bounds writes); library functions without
// a body in the project (the C library, compiled parts of the C++ library) don't use
// topstack, and only call code they're given as function pointers; function pointers
// and virtual calls only reach functions defined in the project; and a stack is used by
// one thread, as topstack requires.
#include "clang/AST/ExprCXX.h"
#include "clang/AST/RecursiveASTVisitor.h"
#include "clang/Frontend/ASTUnit.h"
#include "clang/Index/USRGeneration.h"
#include "clang/Tooling/CommonOptionsParser.h"
#include "clang/Tooling/Tooling.h"
#include "llvm/Support/CommandLine.h"

#include <algorithm>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>
#include <set>
#include <string>

using namespace clang;

static llvm::cl::OptionCategory Category("topstack-scopes");
static llvm::cl::opt<bool> Fix("fix", llvm::cl::desc("Write the Scopes into the files"),
                               llvm::cl::cat(Category));
static llvm::cl::opt<bool> Explain("explain", llvm::cl::desc("Say why functions get no Scope"),
                                   llvm::cl::cat(Category));
static llvm::cl::opt<bool> LowMemory("low-memory",
                                     llvm::cl::desc("Keep one parsed file in memory at a time (slower)"),
                                     llvm::cl::cat(Category));
static llvm::cl::opt<bool> Project("project",
                                   llvm::cl::desc("Read every file in compile_commands.json"),
                                   llvm::cl::cat(Category));

namespace {

// Where memory (or a pointer value, or an index computed from pointers) comes from.
// Heap: objects made with topstack::heap_new, which the innermost open Scope owns,
// whatever stack that Scope is for.
enum class Kind { Plain, StackParam, Global, PtrParam, Other, Heap };
struct Key {
    Kind kind;
    int index = 0;                 // parameter number; -1 is `this`
    std::string usr;               // for Global: the variable's project-wide name
    std::string name;              //   and how to write it
    bool ptr = false;              //   (a Stack* rather than a Stack)
    bool region = false;           // allocated in the loop body being looked at
    bool operator<(const Key& o) const {
        if (kind != o.kind) return kind < o.kind;
        if (index != o.index) return index < o.index;
        if (region != o.region) return region < o.region;
        return usr < o.usr;
    }
    Key plain() const { Key k = *this; k.region = false; return k; }
    bool operator==(const Key& o) const { return !(*this < o) && !(o < *this); }
    bool is_stack() const { return kind == Kind::Plain || kind == Kind::StackParam || kind == Kind::Global || kind == Kind::Other || kind == Kind::Heap; }
};
using Keys = std::set<Key>;

struct Summary {
    Keys allocs;               // stacks on which memory survives the return
    Keys returns;              // what the result may point into
    Keys leaks;                // stacks whose memory escapes other than by the result
    std::set<int> captured;    // pointer parameters kept beyond the call
    std::map<int, Keys> outs;  // stored into what parameter i refers to (an out-parameter)
    bool opaque = false;       // calls something unknown that may allocate and keep it
    // Where indices (integers computed from pointers) get stored in memory, so that a
    // number read back from there still counts as reaching the memory.
    std::set<std::string> index_fields;              // fields, by project-wide name
    std::set<std::string> index_elems;               // element types of raw memory
    bool index_anywhere = false;                     // copied with memcpy and the like
    std::map<int, std::set<std::string>> param_fields, param_elems;  // parameter i stored there
    std::set<int> param_anywhere;                    // parameter i copied with memcpy
    // Functions and lambdas that may be called indirectly: "name|function type|sys",
    // sys = a library function without a body here (assumed not to use topstack).
    std::set<std::string> escaped;
    std::set<std::pair<unsigned, Key>> loop_scopes;  // loop bodies (by brace offset) that get a Scope
    std::string why;           // the first reason something escaped (for --explain)
    bool operator==(const Summary& o) const {
        return allocs == o.allocs && returns == o.returns && leaks == o.leaks &&
               captured == o.captured && opaque == o.opaque && outs == o.outs &&
               index_fields == o.index_fields && index_elems == o.index_elems &&
               index_anywhere == o.index_anywhere && param_fields == o.param_fields &&
               param_elems == o.param_elems && param_anywhere == o.param_anywhere && escaped == o.escaped &&
               loop_scopes == o.loop_scopes;
    }
};

// A declaration's name across the whole project (the same in every file).
std::string usr_of(const Decl* D) {
    llvm::SmallString<128> buf;
    if (index::generateUSRForDecl(D, buf)) return "";
    return std::string(buf);
}
Key global_key(const VarDecl* V) {
    Key k{Kind::Global};
    k.usr = usr_of(V);
    k.name = V->getNameAsString();
    k.ptr = V->getType()->isPointerType();
    return k;
}

// A function type's own noexcept is left out: a noexcept function converts to a plain
// pointer (since C++17 the two types differ), so a call through one may reach the other.
std::string type_key(QualType T) {
    std::string s = T.getCanonicalType().getUnqualifiedType().getAsString();
    static const std::string ne = " noexcept";
    if (T->isFunctionType() && s.size() > ne.size() && s.compare(s.size() - ne.size(), ne.size(), ne) == 0)
        s.resize(s.size() - ne.size());
    return s;
}
// A function's type as a pointer to it would see it (methods: as written, without the class).
std::string fn_type_key(const FunctionDecl* FD) { return type_key(FD->getType()); }

bool in_topstack(const Decl* D) {
    if (auto* ND = dyn_cast<NamedDecl>(D)) {
        std::string n = ND->getQualifiedNameAsString();
        return n.rfind("topstack::", 0) == 0;
    }
    return false;
}

std::string class_name(QualType T) {
    T = T.getNonReferenceType().getCanonicalType();
    if (const auto* P = T->getAs<PointerType>()) T = P->getPointeeType().getCanonicalType();
    if (const CXXRecordDecl* R = T->getAsCXXRecordDecl()) return R->getQualifiedNameAsString();
    return "";
}
bool is_stack_type(QualType T) { return class_name(T) == "topstack::Stack"; }
// topstack::Scope is BasicScope<Stack>; a BasicScope of another kind of stack is not one.
bool is_scope_type(QualType T) {
    if (class_name(T) == "topstack::Scope") return true;
    if (class_name(T) != "topstack::BasicScope") return false;
    T = T.getNonReferenceType().getCanonicalType();
    if (const auto* P = T->getAs<PointerType>()) T = P->getPointeeType().getCanonicalType();
    const auto* S = dyn_cast_or_null<ClassTemplateSpecializationDecl>(T->getAsCXXRecordDecl());
    return S && S->getTemplateArgs().size() == 1 && S->getTemplateArgs()[0].getKind() == TemplateArgument::Type &&
           is_stack_type(S->getTemplateArgs()[0].getAsType());
}
bool is_link_type(QualType T) {
    std::string n = class_name(T);
    return n == "topstack::BasicRef" || n == "topstack::BasicRef16" || n == "topstack::BasicLink8";
}
bool is_packed_type(QualType T) { return class_name(T) == "topstack::Packed"; }
bool is_container_type(QualType T) {
    std::string n = class_name(T);
    return n == "topstack::GrowBuf" || n == "topstack::RecordBuf";
}

const std::set<std::string> alloc_names = {"make", "try_make", "alloc", "try_alloc", "make_array",
                                           "try_make_array", "heap_new"};
// Standard functions that read pointers they're given and keep none of them.
const std::set<std::string> harmless_std = {
    "memcpy", "memmove", "memcmp", "memset", "strlen", "strcmp", "strncmp", "printf",
    "fprintf", "snprintf", "puts", "fputs", "fwrite", "putchar", "std::min", "std::max",
    "std::from_chars", "std::to_chars", "std::abort", "abort", "std::__1::min", "std::__1::max"};

class Analyzer {
public:
    ASTContext* ctx = nullptr;
    const std::map<std::string, Summary>* prev = nullptr;   // last round's summaries, by name
    const std::set<std::string>* defined = nullptr;         // functions with a body in the project
    // Last round's index facts, from every function in the project.
    const std::set<std::string>* index_fields = nullptr;
    const std::set<std::string>* index_elems = nullptr;
    bool index_anywhere = false;

    const std::set<std::string>* escaped = nullptr;                    // may be called indirectly
    bool escaped_collected = false;                                    // `escaped` is filled in (after round 0)
    const std::map<std::string, std::set<std::string>>* overriders = nullptr;   // virtual -> overrides
    bool loops = true;                                                 // look for loop Scopes

    // What a call to G does, if its body is anywhere in the project (the standard
    // library's templates and inline functions included); null if unknown.
    const Summary* callee_summary(const FunctionDecl* G) const {
        if (!G || in_topstack(G)) return nullptr;
        std::string u = usr_of(G->getCanonicalDecl());
        if (!defined->count(u)) return nullptr;
        static const Summary none;
        auto it = prev->find(u);
        return it == prev->end() ? &none : &it->second;
    }

    bool analyzable(const FunctionDecl* FD) const {
        if (!FD || !FD->hasBody()) return false;
        const FunctionDecl* Def = nullptr;
        FD->hasBody(Def);
        if (!Def) return false;
        if (in_topstack(Def)) return false;
        return true;
    }

    // A summary by project-wide name (empty if not computed yet).
    const Summary* by_name(const std::string& u) const {
        static const Summary none;
        if (!defined->count(u)) return nullptr;
        auto it = prev->find(u);
        return it == prev->end() ? &none : &it->second;
    }

    // One pass over F with the current summaries of its callees. Each loop body is
    // looked at first, innermost first: if nothing an iteration allocates outlives the
    // iteration, the body gets a Scope, and that memory no longer counts for F.
    Summary analyze(const FunctionDecl* F) {
        const FunctionDecl* Def = nullptr;
        F->hasBody(Def);
        std::vector<const CompoundStmt*> loops;
        if (Def && Def->getBody() && this->loops) find_loops(Def->getBody(), loops);
        std::set<const Stmt*> scoped_loops;
        std::set<std::pair<unsigned, Key>> found;
        for (const CompoundStmt* B : loops) {
            Walker w(*this, F);
            w.region = B;
            w.scoped_loops = scoped_loops;
            w.run();
            Keys add;
            // Any Scope frees the iteration's heap_new objects: none may leave it.
            bool heap_out = w.region_escapes.count({Kind::Heap}) > 0;
            for (const Key& k : w.region_allocs) {
                bool nameable = k.kind == Kind::Plain || k.kind == Kind::StackParam || k.kind == Kind::Global || k.kind == Kind::Heap;
                if (nameable && !heap_out && !w.region_escapes.count(k) && !w.region_opaque && !w.region_scoped.count(k)) add.insert(k);
            }
            bool already = false;
            for (const Key& k : w.region_allocs) already |= w.region_scoped.count(k) > 0;
            if (!add.empty() || already) scoped_loops.insert(B);
            unsigned off = ctx->getSourceManager().getFileOffset(ctx->getSourceManager().getExpansionLoc(B->getLBracLoc()));
            for (const Key& k : add) found.insert({off, k});
        }
        Walker w(*this, F);
        w.scoped_loops = scoped_loops;
        Summary S = w.run();
        S.loop_scopes = found;
        return S;
    }
    // Loop bodies in S, innermost first (not looking into lambdas, which are functions).
    static void find_loops(const Stmt* S, std::vector<const CompoundStmt*>& out) {
        if (!S || isa<LambdaExpr>(S)) return;
        for (const Stmt* c : S->children()) find_loops(c, out);
        const Stmt* body = nullptr;
        if (auto* L = dyn_cast<ForStmt>(S)) body = L->getBody();
        else if (auto* L = dyn_cast<WhileStmt>(S)) body = L->getBody();
        else if (auto* L = dyn_cast<DoStmt>(S)) body = L->getBody();
        else if (auto* L = dyn_cast<CXXForRangeStmt>(S)) body = L->getBody();
        if (auto* B = dyn_cast_or_null<CompoundStmt>(body)) out.push_back(B);
    }

private:
    struct Walker {
        Analyzer& A;
        const FunctionDecl* F;
        Summary R;
        Keys allocs_here;
        Keys scoped;                                   // stacks F already scopes itself
        std::map<const VarDecl*, Keys> var_keys;
        std::map<const VarDecl*, bool> fresh;          // only ever holds new allocations
        bool changed = false;
        // Looking at one loop body (region): what an iteration allocates, and whether
        // any of it reaches past the iteration.
        const CompoundStmt* region = nullptr;
        std::set<const Stmt*> scoped_loops;            // inner loop bodies freed every iteration
        bool in_region = false;
        int in_scoped = 0;
        int scope_depth = 0;                           // the function's own Scopes open here
        bool escape_leaves = false;                    // an Escape owned by the caller's Scope
        Keys region_allocs, region_escapes, region_scoped;
        bool region_opaque = false;
        bool inside(const Decl* D) {
            if (!region || !D) return false;
            auto& SM = A.ctx->getSourceManager();
            SourceLocation l = SM.getExpansionLoc(D->getBeginLoc());
            SourceLocation a = SM.getExpansionLoc(region->getLBracLoc()), b = SM.getExpansionLoc(region->getRBracLoc());
            return SM.getFileID(l) == SM.getFileID(a) && !SM.isBeforeInTranslationUnit(l, a) &&
                   !SM.isBeforeInTranslationUnit(b, l);
        }
        void region_escape(const Keys& k) {
            for (const Key& x : k) if (x.region) region_escapes.insert(x.plain());
        }
        // A new allocation on stack k here: tagged if it's in the loop body looked at.
        Key fresh_key(Key k) {
            if (in_region && !in_scoped) { k.region = true; region_allocs.insert(k.plain()); }
            return k;
        }

        Walker(Analyzer& a, const FunctionDecl* f) : A(a), F(f) {}

        void note(const std::string& why) {
            if (R.why.empty()) R.why = why;
            if (in_region && R.opaque) region_opaque = true;
        }
        std::string where(const Stmt* S) {
            auto& SM = A.ctx->getSourceManager();
            auto loc = SM.getPresumedLoc(S->getBeginLoc());
            return loc.isValid() ? std::string(" (line ") + std::to_string(loc.getLine()) + ")" : "";
        }

        int param_index(const ParmVarDecl* P) {
            for (unsigned i = 0; i < F->getNumParams(); i++)
                if (F->getParamDecl(i) == P) return int(i);
            return -100;
        }
        bool is_local(const VarDecl* V) { return V->hasLocalStorage() && V->getDeclContext() == F; }
        bool is_local_any(const VarDecl* V) { return V->hasLocalStorage(); }

        void add_var(const VarDecl* V, const Keys& k) {
            if (region && !inside(V)) region_escape(k);
            auto& s = var_keys[V];
            size_t before = s.size();
            s.insert(k.begin(), k.end());
            if (s.size() != before) changed = true;
        }
        void set_not_fresh(const VarDecl* V) {
            auto it = fresh.find(V);
            if (it == fresh.end() || it->second) { fresh[V] = false; changed = true; }
        }
        void leak(const Keys& k, const Stmt* at, const char* what) {
            region_escape(k);
            for (const Key& x : k) {
                if (x.kind == Kind::PtrParam) R.captured.insert(x.index);
                else R.leaks.insert(x);
            }
            if (!k.empty()) note(std::string(what) + where(at));
        }

        // The stack an expression of type Stack names.
        Key stack_key(const Expr* E) {
            E = E->IgnoreParenImpCasts();
            if (auto* U = dyn_cast<UnaryOperator>(E))
                if (U->getOpcode() == UO_Deref) {
                    const Expr* p = U->getSubExpr()->IgnoreParenImpCasts();
                    if (auto* D = dyn_cast<DeclRefExpr>(p)) {
                        if (auto* P = dyn_cast<ParmVarDecl>(D->getDecl())) return {Kind::StackParam, param_index(P)};
                        if (auto* V = dyn_cast<VarDecl>(D->getDecl()))
                            if (V->hasGlobalStorage()) return global_key(V);
                    }
                    return {Kind::Other};
                }
            if (auto* D = dyn_cast<DeclRefExpr>(E)) {
                if (auto* P = dyn_cast<ParmVarDecl>(D->getDecl())) return {Kind::StackParam, param_index(P)};
                if (auto* V = dyn_cast<VarDecl>(D->getDecl())) {
                    if (V->getType()->isReferenceType() && V->getInit()) return stack_key(V->getInit());
                    if (V->hasGlobalStorage()) return global_key(V);
                }
                return {Kind::Other};
            }
            if (auto* C = dyn_cast<CallExpr>(E))
                if (auto* FD = C->getDirectCallee())
                    if (FD->getQualifiedNameAsString() == "topstack::plain_stack") return {Kind::Plain};
            return {Kind::Other};
        }

        // Maps a key in a callee's summary to keys in F, given the call's arguments.
        Keys map_key(const Key& k, const FunctionDecl* G, const CallExpr* C, const Expr* object) {
            switch (k.kind) {
                case Kind::Plain: return {k};
                case Kind::Global: return {k};
                case Kind::Other: return {k};
                case Kind::Heap: return {k};
                case Kind::StackParam: {
                    const Expr* a = arg_for(G, C, object, k.index);
                    return a ? Keys{stack_key(a)} : Keys{{Kind::Other}};
                }
                case Kind::PtrParam: {
                    const Expr* a = arg_for(G, C, object, k.index);
                    return a ? keys(a) : Keys{{Kind::Other}};
                }
            }
            return {};
        }
        const Expr* arg_for(const FunctionDecl* G, const CallExpr* C, const Expr* object, int i) {
            if (i == -1) return object;
            unsigned shift = (isa<CXXOperatorCallExpr>(C) && isa<CXXMethodDecl>(G)) ? 1 : 0;
            if (unsigned(i) + shift < C->getNumArgs()) return C->getArg(i + shift);
            return nullptr;
        }

        // Is E memory this function allocated itself (so stores into it are fine)?
        bool is_fresh(const Expr* E) {
            E = E->IgnoreParenImpCasts();
            if (auto* D = dyn_cast<DeclRefExpr>(E))
                if (auto* V = dyn_cast<VarDecl>(D->getDecl())) {
                    auto it = fresh.find(V);
                    return it != fresh.end() && it->second && is_local(V);
                }
            return direct_alloc(E);
        }
        bool direct_alloc(const Expr* E) {
            E = E->IgnoreParenImpCasts();
            if (auto* M = dyn_cast<CXXMemberCallExpr>(E)) {
                const CXXMethodDecl* MD = M->getMethodDecl();
                return MD && alloc_names.count(MD->getNameAsString()) &&
                       is_stack_type(M->getImplicitObjectArgument()->getType());
            }
            if (auto* C = dyn_cast<CallExpr>(E))
                if (auto* FD = C->getDirectCallee())
                    return in_topstack(FD) && !isa<CXXMethodDecl>(FD) && alloc_names.count(FD->getNameAsString());
            return false;
        }

        // A store of a value with keys k into the place L.
        void store(const Expr* L, const Keys& k, const Stmt* at) {
            if (k.empty()) return;
            L = L->IgnoreParenImpCasts();
            if (is_number(L->getType())) {
                if (auto* M = dyn_cast<MemberExpr>(L)) index_into_field(dyn_cast<FieldDecl>(M->getMemberDecl()), k);
                else if (isa<ArraySubscriptExpr>(L)) index_into_elem(L->getType(), k);
                else if (auto* U = dyn_cast<UnaryOperator>(L)) {
                    if (U->getOpcode() == UO_Deref) {
                        index_into_elem(L->getType(), k);
                        // written through a cast pointer: any memory may hold it
                        if (isa<ExplicitCastExpr>(U->getSubExpr()->IgnoreParens())) R.index_anywhere = true;
                    }
                }
            }
            if (auto* D = dyn_cast<DeclRefExpr>(L)) {
                if (is_captured(D)) {
                    if (auto* V = dyn_cast<VarDecl>(D->getDecl())) add_var(V, k);
                    add_out(-1, k);
                    return;
                }
                if (auto* P = dyn_cast<ParmVarDecl>(D->getDecl()))
                    if (P->getType()->isReferenceType()) { add_out(param_index(P), k); return; }
                if (auto* V = dyn_cast<VarDecl>(D->getDecl())) {
                    if (is_local_any(V) && !V->getType()->isReferenceType()) { add_var(V, k); return; }
                    if (is_local_any(V) && V->getType()->isReferenceType() && V->getInit()) {
                        store(V->getInit(), k, at);
                        return;
                    }
                }
                leak(k, at, "stored in a global");
                return;
            }
            // a.b.c = ..., p->x = ..., p[i] = ..., *p = ...: find what is written into.
            const Expr* base = L;
            for (;;) {
                if (auto* M = dyn_cast<MemberExpr>(base)) {
                    if (M->isArrow()) { base = M->getBase(); break; }
                    base = M->getBase()->IgnoreParenImpCasts();
                    continue;
                }
                if (auto* S = dyn_cast<ArraySubscriptExpr>(base)) { base = S->getBase(); break; }
                if (auto* U = dyn_cast<UnaryOperator>(base))
                    if (U->getOpcode() == UO_Deref) { base = U->getSubExpr(); break; }
                if (auto* O = dyn_cast<CXXOperatorCallExpr>(base))
                    if (O->getNumArgs() >= 1 && (O->getOperator() == OO_Star || O->getOperator() == OO_Arrow ||
                                                 O->getOperator() == OO_Subscript)) {
                        base = O->getArg(0);
                        break;
                    }
                // a value: a local struct, written in place
                store_into_value(base, k, at);
                return;
            }
            store_through(base, k, at);
        }
        // A store into what the pointer P points to.
        void store_through(const Expr* P, const Keys& k, const Stmt* at) {
            if (k.empty()) return;
            P = P->IgnoreParenCasts();      // (void*)p is still p
            // An array or struct inside an object: s.arr is inside s, p->arr inside *p. A
            // pointer kept in a field (s.ptr, p->ptr) points anywhere: that's not here.
            if (auto* M = dyn_cast<MemberExpr>(P)) {
                QualType MT = M->getMemberDecl()->getType();
                if (MT->isArrayType() || MT->isRecordType()) {
                    if (M->isArrow()) store_through(M->getBase(), k, at);
                    else store_into_value(M->getBase(), k, at);
                    return;
                }
            }
            if (is_fresh(P)) {
                if (auto* D = dyn_cast<DeclRefExpr>(P))
                    if (auto* V = dyn_cast<VarDecl>(D->getDecl())) add_var(V, k);
                return;
            }
            if (auto* U = dyn_cast<UnaryOperator>(P))
                if (U->getOpcode() == UO_AddrOf) { store(U->getSubExpr(), k, at); return; }
            if (isa<CXXThisExpr>(P)) { add_out(-1, k); return; }
            if (auto* D = dyn_cast<DeclRefExpr>(P)) {
                if (auto* Prm = dyn_cast<ParmVarDecl>(D->getDecl())) { add_out(param_index(Prm), k); return; }
                // through a pointer into a local array or struct (decayed): still local
                if (auto* V = dyn_cast<VarDecl>(D->getDecl()))
                    if (is_local(V) && (V->getType()->isArrayType() || V->getType()->isRecordType())) {
                        add_var(V, k);
                        return;
                    }
            }
            leak(k, at, "stored into memory that may outlive the function");
        }
        void add_out(int i, const Keys& k) {
            region_escape(k);
            auto& o = R.outs[i];
            o.insert(k.begin(), k.end());
        }
        // An index (a number with keys) written into a field or into raw memory.
        void index_into_field(const FieldDecl* FD, const Keys& k) {
            if (k.empty() || !FD) return;
            std::string u = usr_of(FD);
            for (const Key& x : k) {
                if (x.kind == Kind::PtrParam) R.param_fields[x.index].insert(u);
                else R.index_fields.insert(u);
            }
        }
        void index_into_elem(QualType T, const Keys& k) {
            if (k.empty()) return;
            std::string t = type_key(T);
            for (const Key& x : k) {
                if (x.kind == Kind::PtrParam) R.param_elems[x.index].insert(t);
                else R.index_elems.insert(t);
            }
        }
        // Every number field of record type T (and its nested records) may now hold an index.
        void index_into_all_fields(QualType T, const Keys& k, int depth = 0) {
            const CXXRecordDecl* RD = T->getAsCXXRecordDecl();
            if (!RD || !RD->hasDefinition() || depth > 4) return;
            for (const FieldDecl* FD : RD->fields()) {
                QualType FT = FD->getType();
                if (FT->isArithmeticType() || FT->isEnumeralType()) index_into_field(FD, k);
                else if (FT->isRecordType()) index_into_all_fields(FT, k, depth + 1);
                else if (FT->isArrayType()) index_into_elem(QualType(FT->getPointeeOrArrayElementType(), 0), k);
            }
            for (const auto& B : RD->bases()) index_into_all_fields(B.getType(), k, depth + 1);
        }
        bool is_number(QualType T) { return T->isArithmeticType() || T->isEnumeralType(); }

        // Inside a lambda: is this a variable of the function around it?
        bool in_lambda() const {
            auto* M = dyn_cast<CXXMethodDecl>(F);
            return M && M->getParent()->isLambda();
        }
        bool is_captured(const DeclRefExpr* D) const { return in_lambda() && D->refersToEnclosingVariableOrCapture(); }

        // The variables a lambda captures by reference (its body may write them).
        std::map<const CXXRecordDecl*, std::vector<const VarDecl*>> byref;
        const CXXRecordDecl* closure_class(QualType T) {
            const CXXRecordDecl* RD = T.getNonReferenceType()->getAsCXXRecordDecl();
            return RD && RD->isLambda() ? RD : nullptr;
        }
        void store_var(const VarDecl* V, const Keys& k, const Stmt* at) {
            if (k.empty()) return;
            if (auto* P = dyn_cast<ParmVarDecl>(V)) {
                if (P->getType()->isReferenceType()) add_out(param_index(P), k);
                else add_var(V, k);
                return;
            }
            if (V->hasLocalStorage()) {
                if (V->getType()->isReferenceType() && V->getInit()) store(V->getInit(), k, at);
                else add_var(V, k);
                return;
            }
            leak(k, at, "stored in a global");
        }

        // What calling a callable whose summary is S does here, with unknown arguments
        // (an indirect call, or a call from library code): its effects, and its writes
        // into the variables it captured by reference.
        void apply_unknown_call(const Summary& S, const CXXRecordDecl* closure, const Keys& closure_keys,
                                const Stmt* at) {
            auto unknown = [&](const Key& k) -> Keys {
                if (k.kind == Kind::Plain || k.kind == Kind::Global || k.kind == Kind::Other || k.kind == Kind::Heap) return {k};
                if (k.kind == Kind::PtrParam && k.index == -1) return closure_keys;
                return {{Kind::Other}};
            };
            for (auto& k : S.allocs) for (auto& m : unknown(k)) allocs_here.insert(m);
            for (auto& k : S.leaks) for (auto& m : unknown(k)) leak({m}, at, "an indirect call lets memory escape");
            if (S.captured.count(-1)) leak(closure_keys, at, "a lambda keeps what it captured");
            if (S.opaque) { R.opaque = true; note("an indirect call reaches unknown code" + where(at)); }
            if (!S.index_fields.empty() || !S.index_elems.empty()) {
                R.index_fields.insert(S.index_fields.begin(), S.index_fields.end());
                R.index_elems.insert(S.index_elems.begin(), S.index_elems.end());
            }
            R.index_anywhere |= S.index_anywhere;
            if (closure) {
                auto it = S.outs.find(-1);
                if (it != S.outs.end()) {
                    Keys mapped;
                    for (auto& k : it->second) for (auto& m : unknown(k)) mapped.insert(m);
                    for (const VarDecl* V : byref[closure]) store_var(V, mapped, at);
                }
            }
        }
        // A method run on an object whose value has keys `obj` (a destructor at the end
        // of a variable's life, `delete`, a compiler-written member): what it does, with
        // its writes into *this going into `self` (the variable) when known.
        void run_method(const CXXMethodDecl* M, const Keys& obj, const VarDecl* self, const Stmt* at, int depth = 0) {
            if (!M || depth > 6 || in_topstack(M)) return;
            if (const Summary* S = A.callee_summary(M)) {
                for (auto& k : S->allocs) if (k.kind != Kind::PtrParam) allocs_here.insert(k.kind == Kind::StackParam ? Key{Kind::Other} : k);
                for (auto& k : S->leaks) leak({k.kind == Kind::StackParam ? Key{Kind::Other} : k}, at, "a destructor or member lets memory escape");
                if (S->captured.count(-1)) leak(obj, at, "a destructor or member keeps the object's pointers");
                if (S->opaque) { R.opaque = true; note("a destructor or member reaches unknown code" + where(at)); }
                auto it = S->outs.find(-1);
                if (it != S->outs.end() && !it->second.empty()) {
                    Keys mapped;
                    for (auto& k : it->second) {
                        if (k.kind == Kind::PtrParam && k.index == -1) mapped.insert(obj.begin(), obj.end());
                        else if (k.kind == Kind::PtrParam || k.kind == Kind::StackParam) mapped.insert({Kind::Other});
                        else mapped.insert(k);
                    }
                    if (self) store_var(self, mapped, at);
                    else leak(mapped, at, "a member writes into an object it doesn't own");
                }
                return;
            }
            if (M->isTrivial()) return;
            if (M->isImplicit() || M->isDefaulted()) { run_members(M, obj, self, at, depth); return; }
            if (!M->hasBody() && !A.ctx->getSourceManager().isInSystemHeader(M->getLocation())) {
                R.opaque = true;
                note("calls " + M->getQualifiedNameAsString() + ", whose body the tool can't see" + where(at));
            }
        }
        // A compiler-written constructor, destructor or assignment: the same member of
        // each base and field.
        void run_members(const CXXMethodDecl* M, const Keys& obj, const VarDecl* self, const Stmt* at, int depth) {
            const CXXRecordDecl* RD = M->getParent();
            if (!RD || !RD->hasDefinition()) return;
            auto same_member = [&](const CXXRecordDecl* X) -> const CXXMethodDecl* {
                if (!X || !X->hasDefinition()) return nullptr;
                if (isa<CXXDestructorDecl>(M)) return X->getDestructor();
                if (auto* C = dyn_cast<CXXConstructorDecl>(M)) {
                    for (const CXXConstructorDecl* Y : X->ctors()) {
                        if (C->isCopyConstructor() && Y->isCopyConstructor()) return Y;
                        if (C->isMoveConstructor() && Y->isMoveConstructor()) return Y;
                        if (C->isDefaultConstructor() && Y->isDefaultConstructor()) return Y;
                    }
                    return nullptr;
                }
                for (const CXXMethodDecl* Y : X->methods()) {
                    if (M->isCopyAssignmentOperator() && Y->isCopyAssignmentOperator()) return Y;
                    if (M->isMoveAssignmentOperator() && Y->isMoveAssignmentOperator()) return Y;
                }
                return nullptr;
            };
            std::vector<QualType> parts;
            for (const auto& B : RD->bases()) parts.push_back(B.getType());
            for (const FieldDecl* FD : RD->fields()) parts.push_back(FD->getType());
            for (QualType T : parts) {
                while (const ArrayType* AT = T->getAsArrayTypeUnsafe()) T = AT->getElementType();
                if (const CXXRecordDecl* X = T->getAsCXXRecordDecl())
                    run_method(same_member(X), obj, self, at, depth + 1);
            }
        }
        // The destructor that runs when a value of type T dies.
        void destroy(QualType T, const Keys& obj, const VarDecl* self, const Stmt* at) {
            while (const ArrayType* AT = T->getAsArrayTypeUnsafe()) T = AT->getElementType();
            const CXXRecordDecl* RD = T->getAsCXXRecordDecl();
            if (!RD || !RD->hasDefinition() || RD->hasTrivialDestructor()) return;
            run_method(RD->getDestructor(), obj, self, at);
        }

        // An indirect call through a pointer of function type `type` (empty: any type):
        // any function or lambda of that type whose address the project takes. Gives what
        // the result may point into: what those functions return, or an argument.
        Keys indirect_call(const CallExpr* C, const std::string& type) {
            if (!A.escaped) { R.opaque = true; return {{Kind::Other}}; }
            Keys out;
            bool known = false;
            for (const std::string& e : *A.escaped) {
                size_t a = e.find('|'), b = e.rfind('|');
                std::string u = e.substr(0, a), t = e.substr(a + 1, b - a - 1);
                bool sys = e.substr(b + 1) == "sys";
                if (!type.empty() && t != type) continue;
                known = true;
                if (const Summary* S = A.by_name(u)) {
                    apply_unknown_call(*S, nullptr, {{Kind::Other}}, C);
                    for (const Key& k : S->returns) {
                        if (k.kind == Kind::PtrParam && k.index >= 0) continue;   // an argument: below
                        if (k.kind == Kind::PtrParam || k.kind == Kind::StackParam) out.insert({Kind::Other});
                        else out.insert(k.is_stack() && in_region && !in_scoped ? fresh_key(k.plain()) : k);
                    }
                }
                else if (!sys) { R.opaque = true; out.insert({Kind::Other}); note("an indirect call may reach unknown code" + where(C)); }
            }
            // None found: unknown. (In the first round none have been collected yet, and a
            // guess made then would keep itself going through index_anywhere.)
            if (!known && A.escaped_collected) out.insert({Kind::Other});
            for (const Expr* a : C->arguments()) {
                Keys k = keys(a);
                leak(k, C, "passed to an indirect call");
                out.insert(k.begin(), k.end());
            }
            return out;
        }
        // A number read from a field or from raw memory: an index if indices go there.
        bool field_holds_index(const ValueDecl* D) {
            if (A.index_anywhere) return true;
            auto* FD = dyn_cast_or_null<FieldDecl>(D);
            return FD && A.index_fields && A.index_fields->count(usr_of(FD));
        }
        bool elem_holds_index(QualType T) {
            if (A.index_anywhere) return true;
            return A.index_elems && A.index_elems->count(type_key(T));
        }
        void store_into_value(const Expr* base, const Keys& k, const Stmt* at) {
            base = base->IgnoreParenImpCasts();
            if (auto* D = dyn_cast<DeclRefExpr>(base))
                if (auto* V = dyn_cast<VarDecl>(D->getDecl()))
                    if (is_local_any(V)) { store(base, k, at); return; }
            if (isa<CXXThisExpr>(base)) { add_out(-1, k); return; }
            leak(k, at, "stored into memory that may outlive the function");
        }

        // What a call does: summaries, topstack's own functions, and the unknown.
        Keys call(const CallExpr* C) {
            const Expr* object = nullptr;
            if (auto* M = dyn_cast<CXXMemberCallExpr>(C)) object = M->getImplicitObjectArgument();
            const FunctionDecl* G = C->getDirectCallee();
            if (auto* O = dyn_cast<CXXOperatorCallExpr>(C))
                if (G && isa<CXXMethodDecl>(G) && O->getNumArgs() >= 1) object = O->getArg(0);

            std::vector<Keys> args;
            for (const Expr* a : C->arguments()) args.push_back(keys(a));
            Keys obj = !object ? Keys{} : !isa<CXXMemberCallExpr>(C) && !args.empty() ? args[0] : keys(object);
            // What follows asks for an argument's keys again. One that is a call itself is remembered until this call is done:
            // worked out twice each time, a chain of n `<<` would take 2^n steps.
            struct Remember {
                std::map<const Expr*, Keys>& in; std::vector<const Expr*> mine;
                void add(const Expr* a, const Keys& k) { if (a && isa<CallExpr>(a->IgnoreUnlessSpelledInSource()) && in.emplace(a, k).second) mine.push_back(a); }   // (also under a temporary: a sum of std::strings)
                ~Remember() { for (const Expr* a : mine) in.erase(a); }
            } remember{known_args, {}};
            for (unsigned i = 0; i < args.size(); i++) remember.add(C->getArg(i), args[i]);
            remember.add(object, obj);

            if (!G && isa<CXXPseudoDestructorExpr>(C->getCallee()->IgnoreParenImpCasts())) return {};
            if (!G) {   // through a function pointer
                keys(C->getCallee());
                QualType T = C->getCallee()->IgnoreParenImpCasts()->getType();
                std::string type;
                if (T->isFunctionPointerType()) type = type_key(T->getPointeeType());
                else if (T->isFunctionType()) type = type_key(T);
                return indirect_call(C, type);
            }
            // A virtual call: the method or any override of it in the project.
            if (auto* M = dyn_cast<CXXMemberCallExpr>(C))
                if (auto* MD = M->getMethodDecl())
                    if (MD->isVirtual() && !MD->hasAttr<FinalAttr>() && !MD->getParent()->hasAttr<FinalAttr>()) {
                        const Expr* callee = M->getCallee()->IgnoreParenImpCasts();
                        bool qualified = isa<MemberExpr>(callee) && cast<MemberExpr>(callee)->hasQualifier();
                        if (!qualified && A.overriders) {
                            auto it = A.overriders->find(usr_of(MD->getCanonicalDecl()));
                            if (it != A.overriders->end()) {
                                for (const std::string& u : it->second) {
                                    if (const Summary* S = A.by_name(u)) apply_unknown_call(*S, nullptr, obj, C);
                                    else { R.opaque = true; note("a virtual call may reach unknown code" + where(C)); }
                                }
                            }
                            for (auto& k : args) leak(k, C, "passed to a virtual call");
                        }
                    }
            std::string name = G->getNameAsString();
            std::string qname = G->getQualifiedNameAsString();

            if (in_topstack(G)) {
                // allocation
                if (alloc_names.count(name)) {
                    // make<T>(args...) builds a T from the arguments: indices among them
                    // end up in T's fields
                    QualType T = C->getType();
                    if (T->isPointerType()) T = T->getPointeeType();
                    else if (const CXXRecordDecl* RD = T->getAsCXXRecordDecl())   // MakeResult<T>
                        for (const FieldDecl* FD : RD->fields())
                            if (FD->getType()->isPointerType()) { T = FD->getType()->getPointeeType(); break; }
                    const CXXRecordDecl* TR = T->getAsCXXRecordDecl();
                    if (TR && TR->hasDefinition() && TR->isAggregate()) {
                        // an aggregate: argument i initializes base or field i
                        std::vector<std::pair<QualType, const FieldDecl*>> parts;
                        for (const auto& B : TR->bases()) parts.push_back({B.getType(), nullptr});
                        for (const FieldDecl* FD : TR->fields()) parts.push_back({FD->getType(), FD});
                        for (size_t i = 0; i < args.size() && i < parts.size(); i++) {
                            if (args[i].empty()) continue;
                            auto [PT, FD] = parts[i];
                            if (FD && is_number(PT)) index_into_field(FD, args[i]);
                            else if (PT->isRecordType()) index_into_all_fields(PT, args[i]);
                            else if (PT->isArrayType()) index_into_elem(QualType(PT->getPointeeOrArrayElementType(), 0), args[i]);
                        }
                    } else if (TR && TR->hasDefinition()) {
                        // the constructor make() calls: the one taking this many arguments
                        const CXXConstructorDecl* pick = nullptr;
                        int found = 0;
                        for (const CXXConstructorDecl* CD : TR->ctors())
                            if (!CD->isCopyOrMoveConstructor() && CD->getNumParams() == C->getNumArgs()) { pick = CD; found++; }
                        const Summary* CS = found == 1 ? A.callee_summary(pick) : nullptr;
                        bool any = false;
                        for (auto& a : args) any |= !a.empty();
                        if (CS) {
                            for (auto& [i, fs] : CS->param_fields)
                                if (i >= 0 && size_t(i) < args.size())
                                    for (auto& f : fs) for (auto& x : args[i]) {
                                        if (x.kind == Kind::PtrParam) R.param_fields[x.index].insert(f);
                                        else R.index_fields.insert(f);
                                    }
                            for (auto& [i, ts] : CS->param_elems)
                                if (i >= 0 && size_t(i) < args.size())
                                    for (auto& t : ts) for (auto& x : args[i]) {
                                        if (x.kind == Kind::PtrParam) R.param_elems[x.index].insert(t);
                                        else R.index_elems.insert(t);
                                    }
                            for (int i : CS->param_anywhere)
                                if (i >= 0 && size_t(i) < args.size())
                                    for (auto& x : args[i]) {
                                        if (x.kind == Kind::PtrParam) R.param_anywhere.insert(x.index);
                                        else R.index_anywhere = true;
                                    }
                        } else if (any) {
                            for (auto& a : args) if (!a.empty()) index_into_all_fields(T, a);
                        }
                    }
                }
                if (qname == "topstack::heap_new") {   // owned by the innermost open Scope
                    if (!in_scoped && scope_depth == 0) allocs_here.insert({Kind::Heap});
                    return {fresh_key({Kind::Heap})};
                }
                if (alloc_names.count(name) && object && is_stack_type(object->getType())) {
                    Key k = stack_key(object);
                    if (!in_scoped) allocs_here.insert(k);
                    return {fresh_key(k)};
                }
                if (alloc_names.count(name) && !isa<CXXMethodDecl>(G)) {
                    if (!in_scoped) allocs_here.insert({Kind::Plain});
                    return {fresh_key({Kind::Plain})};
                }
                // an Escape's ->, * and conversion give the object it holds
                if (object && class_name(object->getType().getNonReferenceType()) == "topstack::Escape") return obj;
                if (object && is_packed_type(object->getType())) return {};   // a number
                // links: their value is the pointer they hold
                if (object && is_link_type(object->getType())) {
                    if (auto* O = dyn_cast<CXXOperatorCallExpr>(C))
                        if (O->getOperator() == OO_Equal && O->getNumArgs() == 2) {
                            store(O->getArg(0), keys(O->getArg(1)), C);
                            return keys(O->getArg(1));
                        }
                    return obj;
                }
                // containers: pushing a pointer in keeps it in the container
                if (object && is_container_type(object->getType())) {
                    Keys in;
                    for (auto& k : args) in.insert(k.begin(), k.end());
                    if (!in.empty()) store_into_value(object, in, C);
                    Keys out = obj;
                    out.insert({Kind::Other});
                    return out;
                }
                if (qname == "topstack::catch_from") {
                    // the callable runs here: its summary counts as F's
                    if (C->getNumArgs() >= 1)
                        if (const CXXRecordDecl* CL = closure_class(C->getArg(0)->getType()))
                            if (const CXXMethodDecl* op = CL->getLambdaCallOperator())
                                if (const Summary* S = A.callee_summary(op)) {
                                    Keys ck = keys(C->getArg(0));
                                    apply_unknown_call(*S, CL, ck, C);
                                    Keys out;
                                    for (auto& k : S->returns) {
                                        if (k.kind == Kind::PtrParam && k.index == -1) out.insert(ck.begin(), ck.end());
                                        else if (k.kind != Kind::PtrParam) out.insert(k);
                                    }
                                    return out;
                                }
                    if (C->getNumArgs() >= 1) {
                        const Expr* f = C->getArg(0)->IgnoreParenImpCasts();
                        const FunctionDecl* callee = nullptr;
                        if (auto* D = dyn_cast<DeclRefExpr>(f)) callee = dyn_cast<FunctionDecl>(D->getDecl());
                        if (auto* U = dyn_cast<UnaryOperator>(f))
                            if (auto* D = dyn_cast<DeclRefExpr>(U->getSubExpr()->IgnoreParenImpCasts()))
                                callee = dyn_cast<FunctionDecl>(D->getDecl());
                        if (const Summary* CS = A.callee_summary(callee)) {
                            const Summary& S = *CS;
                            for (auto& k : S.allocs) allocs_here.insert(k.kind == Kind::Plain || k.kind == Kind::Global || k.kind == Kind::Heap ? k : Key{Kind::Other});
                            for (auto& k : S.leaks) R.leaks.insert(k);
                            R.opaque |= S.opaque;
                            Keys out;
                            for (auto& k : S.returns) if (k.kind != Kind::PtrParam) out.insert(k);
                            return out;
                        }
                        R.opaque = true;
                        note("catch_from with an unknown function" + where(C));
                    }
                    return {{Kind::Other}};
                }
                // anything else in topstack (Scope, mark, rewind, used, fail...) keeps nothing
                return {};
            }

            if (const Summary* GS = A.callee_summary(G)) {
                const Summary& S = *GS;
                for (auto& k : S.allocs)
                    for (auto& m : map_key(k, G, C, object)) {
                        if (!in_scoped) allocs_here.insert(m.plain());
                        if (m.is_stack()) fresh_key(m.plain());
                    }
                for (auto& k : S.leaks) for (auto& m : map_key(k, G, C, object)) {
                    if (m.kind == Kind::PtrParam) R.captured.insert(m.index); else R.leaks.insert(m);
                    // what the callee lets escape may be what it made in this iteration
                    if (in_region && m.is_stack()) region_escapes.insert(m.plain());
                }
                if (!S.leaks.empty()) note("calls " + qname + ", which lets memory escape" + where(C));
                for (int i : S.captured) {
                    const Expr* a = arg_for(G, C, object, i);
                    if (a) leak(keys(a), C, ("passed to " + qname + ", which keeps it").c_str());
                }
                if (S.opaque) {
                    R.opaque = true;
                    if (S.why.rfind("makes a topstack::Escape", 0) == 0)
                        note("calls " + qname + ", which makes a topstack::Escape with no Scope of its own open, so its owner depends on the Scopes around this call" + where(C));
                    else note("calls " + qname + ", which calls unknown code" + where(C));
                }
                for (auto& [i, fs] : S.param_fields) {
                    const Expr* a = arg_for(G, C, object, i);
                    Keys ak = a ? keys(a) : Keys{};
                    for (auto& f : fs) for (auto& x : ak) {
                        if (x.kind == Kind::PtrParam) R.param_fields[x.index].insert(f);
                        else R.index_fields.insert(f);
                    }
                }
                for (auto& [i, ts] : S.param_elems) {
                    const Expr* a = arg_for(G, C, object, i);
                    Keys ak = a ? keys(a) : Keys{};
                    for (auto& t : ts) for (auto& x : ak) {
                        if (x.kind == Kind::PtrParam) R.param_elems[x.index].insert(t);
                        else R.index_elems.insert(t);
                    }
                }
                for (int i : S.param_anywhere) {
                    const Expr* a = arg_for(G, C, object, i);
                    for (auto& x : (a ? keys(a) : Keys{})) {
                        if (x.kind == Kind::PtrParam) R.param_anywhere.insert(x.index);
                        else R.index_anywhere = true;
                    }
                }
                for (auto& [i, ks] : S.outs) {
                    Keys mapped;
                    // what the callee allocated and stored there was allocated in this iteration
                    for (auto& k : ks) for (auto& m : map_key(k, G, C, object))
                        mapped.insert(k.kind != Kind::PtrParam && m.is_stack() && in_region && !in_scoped ? fresh_key(m.plain()) : m);
                    if (mapped.empty()) continue;
                    const Expr* a = arg_for(G, C, object, i);
                    if (!a) { leak(mapped, C, "stored through an argument"); continue; }
                    QualType pt = i == -1 ? QualType() : G->getParamDecl(i)->getType();
                    if (i == -1) {
                        if (const CXXRecordDecl* CL = closure_class(a->getType())) {
                            for (const VarDecl* V : byref[CL]) store_var(V, mapped, C);
                            if (!byref.count(CL) || byref[CL].empty()) store_into_value(a, mapped, C);
                        }
                        else if (a->getType()->isPointerType()) store_through(a, mapped, C);
                        else store_into_value(a, mapped, C);
                    } else if (pt->isReferenceType()) {
                        store(a, mapped, C);
                    } else {
                        store_through(a, mapped, C);
                    }
                }
                Keys out;
                for (auto& k : S.returns)
                    for (auto& m : map_key(k, G, C, object))
                        out.insert(k.kind != Kind::PtrParam && m.is_stack() && in_region && !in_scoped ? fresh_key(m.plain()) : m);   // an argument it hands back isn't new
                return out;
            }

            bool std_fn = A.ctx->getSourceManager().isInSystemHeader(G->getLocation()) ||
                          qname.rfind("std::", 0) == 0 || G->getBuiltinID() != 0 ||
                          G->isReplaceableGlobalAllocationFunction() || G->getLocation().isInvalid();
            if (std_fn) {
                // std::move, std::forward and the like (built in, in Clang): their argument
                static const std::set<std::string> identity = {"move", "forward", "addressof", "__addressof",
                    "as_const", "move_if_noexcept", "launder", "__builtin_addressof", "__builtin_launder",
                    "forward_like", "__builtin_assume_aligned"};
                if (identity.count(name) && C->getNumArgs() >= 1) {
                    for (unsigned i = 1; i < C->getNumArgs(); i++) keys(C->getArg(i));
                    return keys(C->getArg(0));
                }
                if ((name == "memcpy" || name == "memmove" || name == "__builtin_memcpy" ||
                     name == "__builtin_memmove") && C->getNumArgs() >= 2) {
                    Keys src = keys(C->getArg(1));
                    if (!src.empty()) {
                        store_through(C->getArg(0), src, C);
                        for (const Key& x : src) {
                            if (x.kind == Kind::PtrParam) R.param_anywhere.insert(x.index);
                            else R.index_anywhere = true;
                        }
                    }
                    return keys(C->getArg(0));
                }
                bool harmless = harmless_std.count(qname) || harmless_std.count(name) || G->getBuiltinID() != 0;
                // given a function pointer (qsort, atexit, pthread_create): it may call it
                for (const Expr* a : C->arguments()) {
                    QualType T = a->IgnoreParenImpCasts()->getType();
                    if (T->isFunctionPointerType()) indirect_call(C, type_key(T->getPointeeType()));
                    else if (T->isFunctionType()) indirect_call(C, type_key(T));
                    else if (T->isMemberFunctionPointerType()) indirect_call(C, "");
                }
                for (auto& k : args) if (!harmless) leak(k, C, ("passed to " + qname).c_str());
                if (object && !obj.empty() && !harmless) leak(obj, C, ("passed to " + qname).c_str());
                if (qname == "std::min" || qname == "std::max") {
                    Keys out;
                    for (auto& k : args) out.insert(k.begin(), k.end());
                    return out;
                }
                return {};
            }
            // A lambda turned into a function pointer: it may be called through it.
            if (auto* CV = dyn_cast<CXXConversionDecl>(G))
                if (CV->getParent()->isLambda() && CV->getConversionType()->isPointerType())
                    if (const CXXMethodDecl* op = CV->getParent()->getLambdaCallOperator())
                        R.escaped.insert(usr_of(op->getCanonicalDecl()) + "|" +
                                         type_key(CV->getConversionType()->getPointeeType()) + "|");
            if (auto* MD = dyn_cast<CXXMethodDecl>(G))
                if (MD->isTrivial() || MD->isImplicit() || MD->isDefaulted()) {
                    if (!MD->isTrivial()) run_members(MD, obj, nullptr, C, 0);
                    return obj;
                }
            // a function whose body the tool can't see (another file, a prebuilt library)
            R.opaque = true;
            note("calls " + qname + ", whose body the tool can't see" + where(C));
            for (auto& k : args) leak(k, C, "passed to a function in another file");
            return {{Kind::Other}};
        }

        // Keys of the value of E.
        std::map<const Expr*, Keys> known_args;      // see call()
        Keys keys(const Expr* E) {
            if (!E) return {};
            if (!known_args.empty()) if (auto it = known_args.find(E); it != known_args.end()) return it->second;
            E = E->IgnoreParens();
            if (auto* Cast = dyn_cast<CastExpr>(E)) {
                if (Cast->getCastKind() == CK_PointerToIntegral) {
                    Keys k = keys(Cast->getSubExpr());
                    leak(k, E, "a pointer turned into an integer");
                    return {};
                }
                if (Cast->getCastKind() == CK_UserDefinedConversion)
                    if (const CXXRecordDecl* CL = closure_class(Cast->getSubExpr()->getType()))
                        if (E->getType()->isPointerType() || E->getType()->isMemberPointerType() ||
                            E->getType()->isBlockPointerType())
                            if (const CXXMethodDecl* op = CL->getLambdaCallOperator())
                                R.escaped.insert(usr_of(op->getCanonicalDecl()) + "|" +
                                                 type_key(E->getType()->getPointeeType()) + "|");
                if (Cast->getCastKind() == CK_LValueToRValue || Cast->getCastKind() == CK_NoOp ||
                    Cast->getCastKind() == CK_BitCast || Cast->getCastKind() == CK_ArrayToPointerDecay ||
                    Cast->getCastKind() == CK_DerivedToBase || Cast->getCastKind() == CK_BaseToDerived ||
                    Cast->getCastKind() == CK_UncheckedDerivedToBase || Cast->getCastKind() == CK_ConstructorConversion ||
                    Cast->getCastKind() == CK_UserDefinedConversion || Cast->getCastKind() == CK_NullToPointer ||
                    Cast->getCastKind() == CK_IntegralToPointer)
                    return keys(Cast->getSubExpr());
                if (Cast->getCastKind() == CK_IntegralToBoolean || Cast->getCastKind() == CK_PointerToBoolean ||
                    Cast->getCastKind() == CK_IntegralToFloating || Cast->getCastKind() == CK_FloatingToIntegral) {
                    keys(Cast->getSubExpr());
                    return {};
                }
                return keys(Cast->getSubExpr());   // integer casts keep an index an index
            }
            if (auto* D = dyn_cast<DeclRefExpr>(E)) {
                if (auto* FD = dyn_cast<FunctionDecl>(D->getDecl())) {
                    // its address is taken: it may be called through a pointer of its type
                    bool sys = !FD->hasBody() && (A.ctx->getSourceManager().isInSystemHeader(FD->getLocation()) ||
                                                  FD->getBuiltinID() != 0 || FD->getLocation().isInvalid());
                    R.escaped.insert(usr_of(FD->getCanonicalDecl()) + "|" + fn_type_key(FD) + (sys ? "|sys" : "|"));
                    return {};
                }
                if (is_captured(D))
                    if (auto* V = dyn_cast<VarDecl>(D->getDecl())) {
                        Keys k = var_keys[V];
                        k.insert({Kind::PtrParam, -1});              // reached through the closure
                        return k;
                    }
                if (auto* P = dyn_cast<ParmVarDecl>(D->getDecl())) {
                    Keys k = var_keys[P];
                    k.insert({Kind::PtrParam, param_index(P)});   // numbers too: an index may come in
                    return k;
                }
                if (auto* V = dyn_cast<VarDecl>(D->getDecl())) {
                    if (V->getType()->isReferenceType() && V->getInit() && is_local_any(V)) return keys(V->getInit());
                    if (is_local_any(V)) return var_keys[V];
                }
                return {};
            }
            if (isa<CXXThisExpr>(E)) return {{Kind::PtrParam, -1}};
            if (auto* C = dyn_cast<CallExpr>(E)) return call(C);
            if (auto* Ctor = dyn_cast<CXXConstructExpr>(E)) {
                if (class_name(E->getType()) == "topstack::Escape") {
                    bool copy = false;
                    for (const Expr* a : Ctor->arguments()) copy |= class_name(a->getType()) == "topstack::Escape";
                    if (!copy) {
                        // Made for the Scope outside the innermost one. With two of this
                        // function's own Scopes open, that owner is here; with one, it is the
                        // caller's innermost Scope, so the object is memory this function leaves
                        // to its caller. Either way a new Scope in a loop body around it would
                        // change the owner. With none open, the owner is somewhere up the calls:
                        // a new Scope here or in any caller would change it.
                        for (const Expr* a : Ctor->arguments()) keys(a);
                        if (scope_depth >= 1 && !in_scoped) {
                            if (in_region) region_escapes.insert({Kind::Heap});
                            if (scope_depth == 1) escape_leaves = true;
                            return {{Kind::Heap}};
                        }
                        R.opaque = true;
                        note("makes a topstack::Escape with no Scope of its own open: its owner is the Scope outside the innermost one, so a new Scope here or in a caller would change it" + where(E));
                        return {{Kind::Other}};
                    }
                }
                Keys k;
                std::vector<Keys> parts;
                for (const Expr* a : Ctor->arguments()) { Keys x = keys(a); parts.push_back(x); k.insert(x.begin(), x.end()); }
                const CXXConstructorDecl* CD = Ctor->getConstructor();
                if (const Summary* S = CD ? A.callee_summary(CD) : nullptr) {
                    // where the constructor puts its parameters
                    for (auto& [i, fs] : S->param_fields)
                        if (i >= 0 && unsigned(i) < parts.size() && !parts[i].empty())
                            for (auto& f : fs) for (auto& x : parts[i]) {
                                if (x.kind == Kind::PtrParam) R.param_fields[x.index].insert(f);
                                else R.index_fields.insert(f);
                            }
                    for (auto& [i, ts] : S->param_elems)
                        if (i >= 0 && unsigned(i) < parts.size() && !parts[i].empty())
                            for (auto& t : ts) for (auto& x : parts[i]) {
                                if (x.kind == Kind::PtrParam) R.param_elems[x.index].insert(t);
                                else R.index_elems.insert(t);
                            }
                    if (S->opaque) { R.opaque = true; note("constructs a " + type_key(E->getType()) + ", which calls unknown code" + where(E)); }
                    if (!S->leaks.empty()) note("constructs a " + type_key(E->getType()) + ", which lets memory escape" + where(E));
                    for (auto& lk : S->leaks) { R.leaks.insert(lk); if (in_region && lk.is_stack()) region_escapes.insert(lk.plain()); }
                    for (auto& lk : S->allocs) allocs_here.insert(lk.kind == Kind::StackParam ? Key{Kind::Other} : lk);
                } else {
                    for (auto& x : parts)
                        if (!x.empty()) index_into_all_fields(E->getType(), x);
                    if (CD && !CD->isTrivial() && (CD->isImplicit() || CD->isDefaulted())) run_members(CD, k, nullptr, E, 0);
                    else if (CD && !CD->hasBody() && !in_topstack(CD) &&
                             !A.ctx->getSourceManager().isInSystemHeader(CD->getLocation())) {
                        R.opaque = true;
                        note("constructs with " + CD->getQualifiedNameAsString() + ", whose body the tool can't see" + where(E));
                    }
                }
                return k;
            }
            if (auto* T = dyn_cast<CXXTemporaryObjectExpr>(E)) return keys(static_cast<const CXXConstructExpr*>(T));
            if (auto* L = dyn_cast<InitListExpr>(E)) {
                Keys k;
                std::vector<Keys> parts;
                for (const Expr* a : L->inits()) { Keys x = keys(a); parts.push_back(x); k.insert(x.begin(), x.end()); }
                // an aggregate: init i is field i
                if (const RecordDecl* RD = E->getType()->getAsRecordDecl()) {
                    unsigned i = 0;
                    for (const FieldDecl* FD : RD->fields()) {
                        if (i >= parts.size()) break;
                        if (is_number(FD->getType())) index_into_field(FD, parts[i]);
                        else if (FD->getType()->isRecordType() && !parts[i].empty()) {
                            Keys nums;
                            for (auto& x : parts[i]) nums.insert(x);
                            index_into_all_fields(FD->getType(), nums);
                        }
                        i++;
                    }
                } else if (E->getType()->isArrayType()) {
                    for (auto& x : parts) index_into_elem(QualType(E->getType()->getPointeeOrArrayElementType(), 0), x);
                }
                return k;
            }
            // A number read from memory is an index only if indices are stored where it
            // comes from (that field, or raw memory of that type); otherwise it's data.
            bool number = is_number(E->getType());
            if (auto* M = dyn_cast<MemberExpr>(E)) {
                Keys k = keys(M->getBase());
                return number && !field_holds_index(M->getMemberDecl()) ? Keys{} : k;
            }
            if (auto* S = dyn_cast<ArraySubscriptExpr>(E)) {
                keys(S->getIdx());
                Keys k = keys(S->getBase());
                return number && !elem_holds_index(E->getType()) ? Keys{} : k;
            }
            if (auto* U = dyn_cast<UnaryOperator>(E)) {
                Keys k = keys(U->getSubExpr());
                if (U->getOpcode() == UO_Deref && number && !elem_holds_index(E->getType())) return {};
                if (U->getOpcode() == UO_Deref || U->getOpcode() == UO_AddrOf || U->isIncrementDecrementOp()) return k;
                return {};
            }
            if (auto* B = dyn_cast<BinaryOperator>(E)) {
                if (B->isAssignmentOp()) {
                    Keys k = keys(B->getRHS());
                    if (B->getOpcode() == BO_Assign) store(B->getLHS(), k, B);
                    else if (B->getLHS()->getType()->isPointerType()) store(B->getLHS(), keys(B->getLHS()), B);
                    return k;
                }
                Keys l = keys(B->getLHS()), r = keys(B->getRHS());
                if (B->getOpcode() == BO_Comma) return r;
                if (B->isComparisonOp() || B->isLogicalOp()) return {};
                // Arithmetic keeps what its operands came from: a pointer difference is
                // an index, and base + index reaches the memory again.
                l.insert(r.begin(), r.end());
                return l;
            }
            if (auto* Cond = dyn_cast<AbstractConditionalOperator>(E)) {
                keys(Cond->getCond());
                Keys a = keys(Cond->getTrueExpr()), b = keys(Cond->getFalseExpr());
                a.insert(b.begin(), b.end());
                return a;
            }
            if (auto* Lam = dyn_cast<LambdaExpr>(E)) {
                // A closure holds what it captures; its body is analyzed as a function
                // (its call operator), and calling it applies that summary here.
                Keys k;
                auto& refs = byref[Lam->getLambdaClass()];
                for (const LambdaCapture& c : Lam->captures()) {
                    if (c.capturesVariable())
                        if (auto* V = dyn_cast<VarDecl>(c.getCapturedVar())) {
                            Keys x = var_keys[V];
                            if (auto* P = dyn_cast<ParmVarDecl>(V)) x.insert({Kind::PtrParam, param_index(P)});
                            else if (V->getType()->isReferenceType() && V->getInit()) { Keys y = keys(V->getInit()); x.insert(y.begin(), y.end()); }
                            k.insert(x.begin(), x.end());
                            if (c.getCaptureKind() == LCK_ByRef &&
                                std::find(refs.begin(), refs.end(), V) == refs.end()) refs.push_back(V);
                        }
                    if (c.capturesThis()) k.insert({Kind::PtrParam, -1});
                }
                for (const Expr* init : Lam->capture_inits()) if (init) { Keys x = keys(init); k.insert(x.begin(), x.end()); }
                // a lambda that may be called indirectly: as if called here, now
                const CXXMethodDecl* op = Lam->getCallOperator();
                if (op && A.escaped) {
                    std::string me = usr_of(op->getCanonicalDecl()) + "|";
                    auto it = A.escaped->lower_bound(me);
                    if (it != A.escaped->end() && it->rfind(me, 0) == 0)
                        if (const Summary* S = A.by_name(usr_of(op->getCanonicalDecl())))
                            apply_unknown_call(*S, Lam->getLambdaClass(), k, E);
                }
                return k;
            }
            if (auto* Mat = dyn_cast<MaterializeTemporaryExpr>(E)) return keys(Mat->getSubExpr());
            if (auto* Bind = dyn_cast<CXXBindTemporaryExpr>(E)) {
                Keys k = keys(Bind->getSubExpr());
                destroy(Bind->getType(), k, nullptr, E);
                return k;
            }
            if (auto* Cl = dyn_cast<ExprWithCleanups>(E)) return keys(Cl->getSubExpr());
            if (auto* Def = dyn_cast<CXXDefaultArgExpr>(E)) return keys(Def->getExpr());
            if (auto* Def = dyn_cast<CXXDefaultInitExpr>(E)) return keys(Def->getExpr());
            if (isa<IntegerLiteral, FloatingLiteral, CharacterLiteral, StringLiteral, CXXBoolLiteralExpr,
                    CXXNullPtrLiteralExpr, UnaryExprOrTypeTraitExpr, SizeOfPackExpr, CXXScalarValueInitExpr>(E))
                return {};
            if (auto* Th = dyn_cast<CXXThrowExpr>(E)) {
                leak(keys(Th->getSubExpr()), E, "thrown");
                return {};
            }
            if (auto* N = dyn_cast<CXXNewExpr>(E)) {
                // The new object holds what it's built from; placement new writes it
                // into the memory it's given.
                Keys init = N->getInitializer() ? keys(N->getInitializer()) : Keys{};
                if (N->getNumPlacementArgs() >= 1) {
                    Keys place = keys(N->getPlacementArg(0));
                    for (unsigned i = 1; i < N->getNumPlacementArgs(); i++) keys(N->getPlacementArg(i));
                    store_through(N->getPlacementArg(0), init, E);
                    if (is_number(N->getAllocatedType())) index_into_elem(N->getAllocatedType(), init);
                    place.insert(init.begin(), init.end());
                    return place;
                }
                if (N->getArraySize()) keys(*N->getArraySize());
                if (const CXXConstructExpr* CE = N->getConstructExpr()) (void)CE;   // keys() above covered it
                if (const FunctionDecl* OpNew = N->getOperatorNew())
                    if (!OpNew->isReplaceableGlobalAllocationFunction() && !A.callee_summary(OpNew) &&
                        !A.ctx->getSourceManager().isInSystemHeader(OpNew->getLocation())) {
                        R.opaque = true;
                        note("a class-specific operator new the tool can't see" + where(E));
                    }
                return init;
            }
            if (auto* Del = dyn_cast<CXXDeleteExpr>(E)) {
                Keys k = keys(Del->getArgument());
                destroy(Del->getDestroyedType(), k, nullptr, E);
                return {};
            }
            // anything else: what its parts could hold
            Keys k;
            for (const Stmt* c : E->children())
                if (auto* x = dyn_cast_or_null<Expr>(c)) { Keys y = keys(x); k.insert(y.begin(), y.end()); }
            return k;
        }

        void stmt(const Stmt* S, bool top_level) {
            if (!S) return;
            if (auto* E = dyn_cast<Expr>(S)) { keys(E); return; }
            if (auto* Ret = dyn_cast<ReturnStmt>(S)) {
                Keys k = keys(Ret->getRetValue());
                region_escape(k);
                R.returns.insert(k.begin(), k.end());
                return;
            }
            if (auto* DS = dyn_cast<DeclStmt>(S)) {
                for (const Decl* D : DS->decls())
                    if (auto* V = dyn_cast<VarDecl>(D)) {
                        if (is_scope_type(V->getType())) {
                            Key k{Kind::Plain};
                            if (auto* CE = dyn_cast_or_null<CXXConstructExpr>(V->getInit()))
                                if (CE->getNumArgs() >= 1) k = stack_key(CE->getArg(0));
                            if (top_level) { scoped.insert(k); scoped.insert({Kind::Heap}); }
                            scope_depth++;
                            continue;
                        }
                        if (!V->getInit()) {
                            if (!V->isStaticLocal()) destroy(V->getType(), var_keys[V], V, DS);
                            continue;
                        }
                        if (V->getType()->isReferenceType()) { keys(V->getInit()); continue; }
                        Keys k = keys(V->getInit());
                        if (V->isStaticLocal()) { leak(k, V->getInit(), "stored in a static variable"); continue; }
                        add_var(V, k);
                        destroy(V->getType(), var_keys[V], V, DS);
                        bool f = direct_alloc(V->getInit());
                        if (!fresh.count(V)) { fresh[V] = f; changed = true; }
                        else if (!f) set_not_fresh(V);
                    }
                return;
            }
            if (auto* CS = dyn_cast<CompoundStmt>(S)) {
                bool enter = CS == region, skip = scoped_loops.count(CS) > 0;
                int depth_at_entry = scope_depth;
                if (enter) in_region = true;
                if (skip) in_scoped++;
                if (enter)   // a Scope the body already has
                    for (const Stmt* c : CS->body())
                        if (auto* DS = dyn_cast<DeclStmt>(c))
                            for (const Decl* D : DS->decls())
                                if (auto* V = dyn_cast<VarDecl>(D))
                                    if (is_scope_type(V->getType())) {
                                        Key k{Kind::Plain};
                                        if (auto* CE = dyn_cast_or_null<CXXConstructExpr>(V->getInit()))
                                            if (CE->getNumArgs() >= 1) k = stack_key(CE->getArg(0));
                                        region_scoped.insert(k);
                                        region_scoped.insert({Kind::Heap});
                                    }
                for (const Stmt* c : CS->body()) {
                    if (!in_region || in_scoped) { stmt(c, false); continue; }
                    bool before = R.opaque;     // unknown code reached inside the body?
                    R.opaque = false;
                    stmt(c, false);
                    if (R.opaque) region_opaque = true;
                    R.opaque |= before;
                }
                if (enter) in_region = false;
                if (skip) in_scoped--;
                scope_depth = depth_at_entry;
                return;
            }
            for (const Stmt* c : S->children()) stmt(c, false);
        }

        Summary run() {
            const FunctionDecl* Def = nullptr;
            F->hasBody(Def);
            F = Def;
            if (F->getBody() && isa<CoroutineBodyStmt>(F->getBody())) {
                R.opaque = true;                 // a coroutine's frame outlives the call
                note("a coroutine");
                return R;
            }
            const auto* Body = dyn_cast_or_null<CompoundStmt>(F->getBody());
            if (!Body) return R;
            // assignments to a variable after its declaration make it not fresh: find them
            for (int round = 0; round < 20; round++) {
                changed = false;
                R = Summary{};
                allocs_here.clear();
                scoped.clear();
                scope_depth = 0;
                escape_leaves = false;
                if (auto* CD = dyn_cast<CXXConstructorDecl>(F))
                    for (const CXXCtorInitializer* I : CD->inits()) {
                        Keys k = keys(I->getInit());
                        if (const FieldDecl* FD = I->getMember()) {
                            if (is_number(FD->getType())) index_into_field(FD, k);
                            else if (FD->getType()->isRecordType() && !k.empty()) index_into_all_fields(FD->getType(), k);
                        }
                        if (!k.empty()) add_out(-1, k);   // into *this
                    }
                for (const Stmt* c : Body->body()) stmt(c, true);
                mark_assigned_not_fresh(Body);
                if (!changed) break;
            }
            for (const Key& k : allocs_here) if (!scoped.count(k.plain())) R.allocs.insert(k.plain());
            if (escape_leaves) R.allocs.insert({Kind::Heap});
            // keys leave the walker without region tags
            auto strip = [](Keys& ks) { Keys o; for (auto& k : ks) o.insert(k.plain()); ks = o; };
            strip(R.returns);
            strip(R.leaks);
            for (auto& [i, ks] : R.outs) strip(ks);
            return R;
        }
        void mark_assigned_not_fresh(const Stmt* S) {
            if (!S) return;
            if (auto* B = dyn_cast<BinaryOperator>(S))
                if (B->isAssignmentOp())
                    if (auto* D = dyn_cast<DeclRefExpr>(B->getLHS()->IgnoreParenImpCasts()))
                        if (auto* V = dyn_cast<VarDecl>(D->getDecl()))
                            if (!direct_alloc(B->getRHS())) set_not_fresh(V);
            if (auto* U = dyn_cast<UnaryOperator>(S))
                if (U->isIncrementDecrementOp())
                    if (auto* D = dyn_cast<DeclRefExpr>(U->getSubExpr()->IgnoreParenImpCasts()))
                        if (auto* V = dyn_cast<VarDecl>(D->getDecl())) set_not_fresh(V);
            for (const Stmt* c : S->children()) mark_assigned_not_fresh(c);
        }
    };
};

class Collector : public RecursiveASTVisitor<Collector> {
public:
    std::vector<const FunctionDecl*> functions;
    bool shouldVisitTemplateInstantiations() const { return true; }
    bool VisitFunctionDecl(FunctionDecl* FD) {
        if (FD->doesThisDeclarationHaveABody() && !FD->isDependentContext()) functions.push_back(FD);
        return true;
    }
    bool VisitLambdaExpr(LambdaExpr* L) {
        if (CXXMethodDecl* op = L->getCallOperator()) {
            if (FunctionTemplateDecl* T = op->getDescribedFunctionTemplate()) {
                for (FunctionDecl* inst : T->specializations())
                    if (inst->doesThisDeclarationHaveABody()) functions.push_back(inst);
            } else if (op->doesThisDeclarationHaveABody() && !op->isDependentContext()) {
                functions.push_back(op);
            }
        }
        return true;
    }
};

// Whether memory on stack k, left by F, can have a Scope at F's start.
// Whether F's body already opens a Scope at its top level.
bool has_own_scope(const FunctionDecl* F) {
    const FunctionDecl* Def = nullptr;
    if (!F->hasBody(Def)) return false;
    if (auto* Body = dyn_cast_or_null<CompoundStmt>(Def->getBody()))
        for (const Stmt* c : Body->body())
            if (auto* DS = dyn_cast<DeclStmt>(c))
                for (const Decl* D : DS->decls())
                    if (auto* V = dyn_cast<VarDecl>(D))
                        if (is_scope_type(V->getType())) return true;
    return false;
}

bool can_scope(const FunctionDecl* F, const Summary& S, const Key& k) {
    bool nameable = k.kind == Kind::Plain || k.kind == Kind::StackParam || k.kind == Kind::Global || k.kind == Kind::Heap;
    bool out = false;
    const Key heap{Kind::Heap};
    // A Scope for any stack also frees the heap_new objects made under it, so none of
    // those may outlive the function either.
    bool heap_out = S.returns.count(heap) || S.leaks.count(heap);
    for (auto& [i, ks] : S.outs) { out |= ks.count(k) > 0; heap_out |= ks.count(heap) > 0; }
    return nameable && !out && !heap_out && !S.returns.count(k) && !S.leaks.count(k) && !S.opaque && !F->isMain() && !(k.kind == Kind::Heap && has_own_scope(F));
}

// Without --project, other files may use a template from a header with other types:
// what this file's instances do says nothing about theirs, so its body gets no Scope.
bool header_template(const FunctionDecl* F, SourceManager& SM) {
    if (Project) return false;
    bool tmpl = false;
    for (const DeclContext* D = F; D && !tmpl; D = D->getParent()) {
        if (auto* G = dyn_cast<FunctionDecl>(D)) tmpl = G->isTemplateInstantiation();
        else if (isa<ClassTemplateSpecializationDecl>(D)) tmpl = true;
    }
    if (!tmpl) return false;
    const FunctionDecl* Def = nullptr;
    F->hasBody(Def);
    return SM.getFileID(SM.getExpansionLoc(Def->getLocation())) != SM.getMainFileID();
}

std::string scope_line(const FunctionDecl* F, const Key& k) {
    switch (k.kind) {
        case Kind::Plain: case Kind::Heap: return "topstack::Scope scope;";
        case Kind::StackParam: {
            const ParmVarDecl* P = F->getParamDecl(k.index);
            std::string n = P->getNameAsString();
            return P->getType()->isPointerType() ? "topstack::Scope scope(*" + n + ");"
                                                 : "topstack::Scope scope(" + n + ");";
        }
        case Kind::Global:
            return k.ptr ? "topstack::Scope scope(*" + k.name + ");" : "topstack::Scope scope(" + k.name + ");";
        default: return "";
    }
}

struct Unit {                       // one parsed file and its functions
    std::unique_ptr<ASTUnit> ast;
    std::vector<const FunctionDecl*> fns;
};

struct Insertion { std::string file; unsigned offset; std::string text; };

}  // namespace

int main(int argc, const char** argv) {
    auto parser = tooling::CommonOptionsParser::create(argc, argv, Category, llvm::cl::ZeroOrMore);
    if (!parser) {
        llvm::errs() << parser.takeError();
        return 1;
    }
    auto real = [](const std::string& p) {
        llvm::SmallString<256> r;
        if (llvm::sys::fs::real_path(p, r)) return p;
        return std::string(r);
    };
    // With no file named, CommonOptionsParser loads no database: load it from -p.
    std::unique_ptr<tooling::CompilationDatabase> own_db;
    tooling::CompilationDatabase* dbp = nullptr;
    std::vector<std::string> named = parser->getSourcePathList();
    if (named.empty()) {
        // -p belongs to CommonOptionsParser; read its value from the registered options
        std::string dir = ".";
        auto& opts = llvm::cl::getRegisteredOptions();
        if (auto it = opts.find("p"); it != opts.end())
            if (auto* o = static_cast<llvm::cl::opt<std::string>*>(it->second); !o->getValue().empty())
                dir = o->getValue();
        std::string err;
        own_db = tooling::CompilationDatabase::autoDetectFromDirectory(dir, err);
        if (!own_db) { llvm::errs() << "topstack-scopes: " << err << "\n"; return 1; }
        dbp = own_db.get();
    } else {
        dbp = &parser->getCompilations();
    }
    auto& db = *dbp;
    std::vector<std::string> files;
    std::set<std::string> have;
    auto add_file = [&](const std::string& f) { if (have.insert(real(f)).second) files.push_back(f); };
    if (Project) for (auto& f : db.getAllFiles()) add_file(f);
    for (auto& f : named) add_file(f);
    if (files.empty()) {
        llvm::errs() << "topstack-scopes: no files (name some, or use --project with -p)\n";
        return 1;
    }
    // Files to report on: the ones named and the project's own headers they include,
    // or, with none named, every file of the project that isn't a system header.
    std::set<std::string> named_real;
    for (auto& f : named) named_real.insert(real(f));

    // Parsed files: all kept in memory, or with --low-memory one at a time, parsed
    // again for each pass. Everything kept across passes is plain data (summaries by
    // project-wide name), so both modes give the same result.
    std::vector<Unit> units(files.size());
    bool had_errors = false;
    auto load = [&](size_t i) {
        if (units[i].ast) return;
        tooling::ClangTool tool(db, {files[i]});
        tool.setPrintErrorMessage(false);
        std::vector<std::unique_ptr<ASTUnit>> asts;
        if (tool.buildASTs(asts) != 0) had_errors = true;
        if (asts.empty()) return;
        Unit& u = units[i];
        u.ast = std::move(asts[0]);
        u.fns.clear();
        Collector col;
        col.TraverseDecl(u.ast->getASTContext().getTranslationUnitDecl());
        Analyzer probe;
        probe.ctx = &u.ast->getASTContext();
        for (auto* F : col.functions) if (probe.analyzable(F)) u.fns.push_back(F);
    };
    auto unload = [&](size_t i) {
        if (!LowMemory) return;
        units[i].fns.clear();
        units[i].ast.reset();
    };

    // First pass: which functions have bodies, their bodies' places, virtual overrides.
    std::set<std::string> defined;
    std::map<std::string, std::pair<std::string, unsigned>> body_of;
    std::map<std::string, std::set<std::string>> overriders;   // each virtual method: itself and its overrides
    for (size_t i = 0; i < units.size(); i++) {
        load(i);
        if (!units[i].ast) continue;
        SourceManager& SM = units[i].ast->getSourceManager();
        for (auto* F : units[i].fns) {
            std::string id = usr_of(F->getCanonicalDecl());
            defined.insert(id);
            const FunctionDecl* Def = nullptr;
            F->hasBody(Def);
            SourceLocation lb = SM.getExpansionLoc(cast<CompoundStmt>(Def->getBody())->getLBracLoc());
            body_of[id] = {real(std::string(SM.getFilename(lb))), SM.getFileOffset(lb)};
            if (auto* M = dyn_cast<CXXMethodDecl>(F))
                if (M->isVirtual()) {
                    overriders[id].insert(id);
                    std::vector<const CXXMethodDecl*> work(M->overridden_methods().begin(), M->overridden_methods().end());
                    while (!work.empty()) {
                        const CXXMethodDecl* B = work.back();
                        work.pop_back();
                        overriders[usr_of(B->getCanonicalDecl())].insert(id);
                        for (auto* BB : B->overridden_methods()) work.push_back(BB);
                    }
                }
        }
        unload(i);
    }
    if (had_errors) llvm::errs() << "topstack-scopes: some files had errors\n";

    // Rounds over the whole project: each reads the last round's summaries, so a
    // function's summary reaches its callers in every file. A Scope found for a function
    // removes its memory from what its callers see. A function defined in several
    // files (inline, templates) gets everything any of them does, and a Scope only if
    // all of them agree.
    std::map<std::string, Summary> summaries;
    std::map<std::string, Keys> suggested;
    std::set<std::string> index_fields, index_elems;
    bool index_anywhere = false;
    std::set<std::string> escaped;
    for (int round = 0; round < 200; round++) {
        std::map<std::string, Summary> next;
        std::map<std::string, Keys> next_sug;
        std::set<std::string> seen;
        for (size_t ui = 0; ui < units.size(); ui++) {
            load(ui);
            if (!units[ui].ast) continue;
            Unit& u = units[ui];
            Analyzer A;
            A.ctx = &u.ast->getASTContext();
            A.prev = &summaries;
            A.defined = &defined;
            A.index_fields = &index_fields;
            A.index_elems = &index_elems;
            A.index_anywhere = index_anywhere;
            A.escaped = &escaped;
            A.escaped_collected = round > 0;
            A.overriders = &overriders;
            for (auto* F : u.fns) {
                std::string id = usr_of(F->getCanonicalDecl());
                bool here = !header_template(F, u.ast->getSourceManager());
                A.loops = here;
                Summary S = A.analyze(F);
                Keys add;
                if (here) for (const Key& k : S.allocs) if (can_scope(F, S, k)) add.insert(k);
                for (const Key& k : add) S.allocs.erase(k);
                if (!seen.count(id)) {
                    seen.insert(id);
                    next[id] = S;
                    next_sug[id] = add;
                } else {
                    Summary& M = next[id];
                    M.allocs.insert(S.allocs.begin(), S.allocs.end());
                    M.returns.insert(S.returns.begin(), S.returns.end());
                    M.leaks.insert(S.leaks.begin(), S.leaks.end());
                    M.captured.insert(S.captured.begin(), S.captured.end());
                    for (auto& [i, ks] : S.outs) M.outs[i].insert(ks.begin(), ks.end());
                    M.opaque |= S.opaque;
                    M.index_fields.insert(S.index_fields.begin(), S.index_fields.end());
                    M.index_elems.insert(S.index_elems.begin(), S.index_elems.end());
                    M.index_anywhere |= S.index_anywhere;
                    for (auto& [i, fs] : S.param_fields) M.param_fields[i].insert(fs.begin(), fs.end());
                    for (auto& [i, ts] : S.param_elems) M.param_elems[i].insert(ts.begin(), ts.end());
                    M.param_anywhere.insert(S.param_anywhere.begin(), S.param_anywhere.end());
                    M.escaped.insert(S.escaped.begin(), S.escaped.end());
                    std::set<std::pair<unsigned, Key>> both_loops;
                    for (auto& x : M.loop_scopes) if (S.loop_scopes.count(x)) both_loops.insert(x);
                    M.loop_scopes = both_loops;
                    if (M.why.empty()) M.why = S.why;
                    Keys both;
                    for (auto& k : next_sug[id]) if (add.count(k)) both.insert(k);
                    for (auto& k : next_sug[id]) if (!add.count(k)) M.allocs.insert(k);   // not scoped everywhere
                    next_sug[id] = both;
                }
            }
            unload(ui);
        }
        // Instances of one body that disagree get no Scope, and keep their memory.
        std::map<std::pair<std::string, unsigned>, std::vector<std::string>> groups;
        for (auto& [id, k] : next_sug) groups[body_of[id]].push_back(id);
        for (auto& [b, ids] : groups) {
            bool agree = true;
            for (auto& id : ids) if (next_sug[id] != next_sug[ids[0]]) agree = false;
            if (agree) continue;
            for (auto& id : ids) {
                next[id].allocs.insert(next_sug[id].begin(), next_sug[id].end());
                next_sug[id].clear();
            }
        }
        std::set<std::string> nf, ne, nesc;
        bool na = false;
        for (auto& [id, S] : next) {
            nesc.insert(S.escaped.begin(), S.escaped.end());
            nf.insert(S.index_fields.begin(), S.index_fields.end());
            ne.insert(S.index_elems.begin(), S.index_elems.end());
            na |= S.index_anywhere;
        }
        bool same = next == summaries && next_sug == suggested && nf == index_fields && ne == index_elems &&
                    na == index_anywhere && nesc == escaped;
        summaries = std::move(next);
        suggested = std::move(next_sug);
        index_fields = std::move(nf);
        index_elems = std::move(ne);
        index_anywhere = na;
        escaped = std::move(nesc);
        if (same) break;
    }

    // Last pass: what to report and where to insert, as plain data per function
    // instance, grouped by body (template instances and functions seen from several
    // files share one); written only where every instance agrees.
    struct Ins { std::string message; Insertion where; };
    struct Rec {
        std::string usr, name, at, why;
        bool reportable = false;
        Keys add;
        std::vector<Ins> fn;                                   // one per key in `add`
        std::map<std::pair<unsigned, Key>, Ins> loops;
    };
    std::map<std::pair<std::string, unsigned>, std::vector<Rec>> recs;
    auto insertion_at = [](SourceManager& SM, const CompoundStmt* B, const std::string& file, const std::string& line) {
        // A body on one line gets the Scope right after its brace; otherwise it goes on
        // a new line after the brace's line (past any comment there), indented like the
        // first statement.
        SourceLocation lbrace = SM.getExpansionLoc(B->getLBracLoc());
        unsigned off = SM.getFileOffset(lbrace);
        bool one_line = !B->body_empty() &&
            SM.getPresumedLineNumber(SM.getExpansionLoc(B->body_front()->getBeginLoc())) == SM.getPresumedLineNumber(lbrace);
        unsigned col = SM.getPresumedColumnNumber(lbrace) - 1 + 4;
        if (!B->body_empty() && !one_line)
            col = SM.getPresumedColumnNumber(SM.getExpansionLoc(B->body_front()->getBeginLoc())) - 1;
        StringRef buf = SM.getBufferData(SM.getFileID(lbrace));
        size_t eol = buf.find('\n', off);
        unsigned line_end = unsigned(eol == StringRef::npos ? buf.size() : eol);
        if (one_line) return Insertion{file, off + 1, " " + line};
        return Insertion{file, line_end, "\n" + std::string(col, ' ') + line};
    };
    for (size_t ui = 0; ui < units.size(); ui++) {
        load(ui);
        if (!units[ui].ast) continue;
        Unit& u = units[ui];
        SourceManager& SM = u.ast->getSourceManager();
        bool unit_named = named_real.count(real(std::string(u.ast->getMainFileName()))) > 0;
        for (auto* F : u.fns) {
            const FunctionDecl* Def = nullptr;
            F->hasBody(Def);
            if (SM.isInSystemHeader(SM.getExpansionLoc(Def->getLocation()))) continue;
            const auto* Body = cast<CompoundStmt>(Def->getBody());
            SourceLocation lb = SM.getExpansionLoc(Body->getLBracLoc());
            std::string file = real(std::string(SM.getFilename(lb)));
            Rec r;
            r.usr = usr_of(F->getCanonicalDecl());
            r.name = Def->getQualifiedNameAsString();
            auto ploc = SM.getPresumedLoc(SM.getExpansionLoc(Def->getLocation()));
            r.at = std::string(ploc.getFilename()) + ":" + std::to_string(ploc.getLine()) + ": ";
            r.reportable = named_real.empty() || named_real.count(file) || unit_named;
            const Summary& S = summaries[r.usr];
            r.why = S.why;
            if (header_template(F, SM)) r.why = "a template in a header, which other files may use with other types (use --project)";
            if (r.why.empty() && S.allocs.count({Kind::Heap}) && has_own_scope(F))
                r.why = "it opens a Scope already; what it leaves on the heap is an Escape for its caller's Scope";
            if (r.why.empty() && S.allocs.empty()) r.why = "nothing it allocates is left after it returns";
            if (r.why.empty() && !S.returns.empty()) r.why = "what it allocates may be returned";
            if (r.why.empty()) for (auto& [i, ks] : S.outs) if (!ks.empty()) r.why = "stored through a parameter";
            r.add = suggested[r.usr];
            for (const Key& k : r.add) {
                if (k.kind == Kind::Heap && r.add.size() > 1) continue;   // another Scope covers it
                std::string line = scope_line(Def, k);
                r.fn.push_back({r.at + "warning: nothing '" + r.name + "' allocates outlives it; add `" + line + "`",
                                insertion_at(SM, Body, file, line)});
            }
            if (!S.loop_scopes.empty()) {
                std::vector<const CompoundStmt*> loops;
                Analyzer::find_loops(Body, loops);
                for (const CompoundStmt* B : loops) {
                    SourceLocation lbrace = SM.getExpansionLoc(B->getLBracLoc());
                    unsigned off = SM.getFileOffset(lbrace);
                    for (auto& [o, k] : S.loop_scopes) {
                        if (o != off) continue;
                        bool other = false;   // another Scope here covers heap_new objects
                        for (auto& [o2, k2] : S.loop_scopes) other |= o2 == off && k2.kind != Kind::Heap;
                        if (k.kind == Kind::Heap && other) continue;
                        std::string line = scope_line(Def, k);
                        auto lp = SM.getPresumedLoc(lbrace);
                        r.loops[{o, k}] = {std::string(lp.getFilename()) + ":" + std::to_string(lp.getLine()) +
                                               ": warning: nothing one iteration of this loop in '" + r.name +
                                               "' allocates outlives the iteration; add `" + line + "`",
                                           insertion_at(SM, B, file, line)};
                    }
                }
            }
            recs[{file, SM.getFileOffset(lb)}].push_back(std::move(r));
        }
        unload(ui);
    }
    std::vector<Insertion> inserts;
    std::vector<std::string> loop_messages;
    for (auto& [where, group] : recs) {
        bool reportable = false;
        for (auto& r : group) reportable |= r.reportable;
        if (!reportable) continue;
        Rec& first = group[0];
        bool agree = true;
        for (auto& r : group) if (r.add != first.add) agree = false;
        if (!agree || first.add.empty()) {
            if (Explain)
                llvm::outs() << first.at << "no Scope for '" << first.name << "': "
                             << (agree ? first.why : std::string("its instances disagree")) << "\n";
        } else {
            for (auto& i : first.fn) { llvm::outs() << i.message << "\n"; inserts.push_back(i.where); }
        }
        for (auto& [key, ins] : first.loops) {
            bool all = true;
            for (auto& r : group) all &= r.loops.count(key) > 0;
            if (!all) continue;
            loop_messages.push_back(ins.message);
            inserts.push_back(ins.where);
        }
    }
    for (auto& m : loop_messages) llvm::outs() << m << "\n";
    if (Fix) {
        // Plain text edits, last first so earlier offsets stay right.
        std::map<std::string, std::vector<Insertion>> by_file;
        for (auto& i : inserts) by_file[i.file].push_back(i);
        for (auto& [file, list] : by_file) {
            std::ifstream in(file, std::ios::binary);
            std::stringstream ss;
            ss << in.rdbuf();
            std::string text = ss.str();
            std::stable_sort(list.begin(), list.end(), [](auto& a, auto& b) { return a.offset > b.offset; });
            for (auto& i : list) text.insert(i.offset, i.text);
            std::ofstream out(file, std::ios::binary);
            out << text;
        }
    }
    return 0;
}
