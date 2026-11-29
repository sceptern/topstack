#include <topstack/records.hpp>

#include <array>
#include <cstdint>
#include <cstdio>
#include <string>
#include <string_view>
#include <vector>

#include <csignal>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

using topstack::Array;
using topstack::overload;
using topstack::RecordBuf;
using topstack::Text;
using topstack::room;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (cond) std::printf("PASS  %s\n", #cond);                     \
        else { std::printf("FAIL  %s  (line %d)\n", #cond, __LINE__);   \
               ++failures; }                                            \
    } while (0)

// Runs f in a child process; true if it stopped with abort() (POSIX only).
template <class F>
static bool aborts(F f) {
    std::fflush(stdout);
    pid_t pid = fork();
    if (pid == 0) {
        int devnull = open("/dev/null", O_WRONLY);
        dup2(devnull, 2);
        f();
        _exit(0);
    }
    int status = 0;
    waitpid(pid, &status, 0);
    return WIFSIGNALED(status) && WTERMSIG(status) == SIGABRT;
}

// The kinds of Goose's records benchmark.
struct Tick {};
struct Move { int32_t id; int16_t dx, dy; };
struct Say  { int32_t id; Text<uint8_t> text; };
struct Quit { int32_t id; uint8_t code; };
using Log = RecordBuf<Tick, Move, Say, Quit>;

// Goose's Order example: several variable parts, and a nested struct.
struct Item  { int32_t sku; uint16_t qty; };            // 8 bytes with its padding
struct Order { int64_t id; Text<uint8_t> customer; Array<Item, uint8_t> items; Text<uint16_t> note; };

// A growing part with fields after it, for open().
struct Doc { Text<uint8_t> title; int32_t before; Array<double, uint32_t> values; int16_t after; };

// Unaligned elements and an std::array field.
struct Samples { uint8_t tag; std::array<char, 3> code; Array<double, uint16_t> xs; };

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);

    // Sizes: a one-byte tag, then the fields packed, a Text as its length then chars.
    {
        Log log;
        CHECK(log.empty() && log.bytes() == 0);
        log.push(Tick{});
        CHECK(log.bytes() == 1);
        log.push(Move{1, 2, 3});
        CHECK(log.bytes() == 1 + 9);
        log.push(Say{4, "hello"});
        CHECK(log.bytes() == 1 + 9 + 11);
        log.push(Quit{5, 6});
        CHECK(log.bytes() == 1 + 9 + 11 + 6);

        RecordBuf<Order> orders;
        orders.push(Order{1, "al", {Item{1, 2}}, "x"});
        CHECK(orders.bytes() == 1 + 8 + 1 + 2 + 1 + 8 + 2 + 1);
    }

    // Every kind read back, in order, with its fields.
    {
        Log log;
        log.push(Move{7, -1, 2});
        log.push(Tick{});
        log.push(Say{8, std::string("hi there")});
        log.push(Quit{9, 255});
        std::string seen;
        long long sum = 0;
        log.for_each(overload{
            [&](const Tick&)   { seen += "T"; },
            [&](const Move& m) { seen += "M"; sum += m.id * 100 + m.dx * 10 + m.dy; },
            [&](const Say& s)  { seen += "S"; sum += s.id; seen += std::string(s.text.view()); },
            [&](const Quit& q) { seen += "Q"; sum += q.id + q.code; },
        });
        CHECK(seen == "MTShi thereQ");
        CHECK(sum == 700 - 10 + 2 + 8 + 9 + 255);
    }

    // push returns the record as stored: its Text points into the buffer.
    {
        Log log;
        Say s = log.push(Say{1, std::string_view("abc")});
        CHECK(s.text.size() == 3 && s.text.view() == "abc");
        s.text[0] = 'x';
        Say r = log.push(Say{2, room(4)});
        for (int i = 0; i < 4; i++) r.text[i] = char('0' + i);
        std::string all;
        log.for_each(overload{
            [&](const Say& x) { all += std::string(x.text.view()) + ","; },
            [](const auto&) {},
        });
        CHECK(all == "xbc,0123,");
    }

    // Several Texts and an Array in one record, and a nested struct with padding.
    {
        RecordBuf<Order> orders;
        std::vector<Item> items = {{441, 2}, {7, 1}, {99, 3}};
        orders.push(Order{1001, "alice", items, "leave at door"});
        orders.push(Order{1002, "bob", {}, ""});
        int n = 0;
        orders.for_each([&](const Order& o) {
            if (n == 0) {
                CHECK(o.id == 1001 && o.customer.view() == "alice");
                CHECK(o.items.size() == 3 && o.items[1].sku == 7 && o.items[2].qty == 3);
                int qty = 0;
                for (Item it : o.items) qty += it.qty;
                CHECK(qty == 6);
                CHECK(o.note.view() == "leave at door");
            } else {
                CHECK(o.id == 1002 && o.customer.view() == "bob" && o.items.empty() && o.note.empty());
            }
            n++;
        });
        CHECK(n == 2);
    }

    // Arrays of unaligned doubles, room() filled with set(), and an std::array field.
    {
        RecordBuf<Samples> rb;
        Samples s = rb.push(Samples{1, {'a', 'b', 'c'}, room(3)});
        for (int i = 0; i < 3; i++) s.xs.set(i, 0.5 * i);
        rb.push(Samples{2, {'x', 'y', 'z'}, {1.25, -2.5}});
        double total = 0;
        std::string codes;
        rb.for_each([&](const Samples& x) {
            for (double d : x.xs) total += d;
            codes.append(x.code.data(), 3);
        });
        CHECK(total == 0.0 + 0.5 + 1.0 + 1.25 - 2.5);
        CHECK(codes == "abcxyz");
    }

    // edit: fixed fields are written back; a Text's chars change in place.
    {
        Log log;
        log.push(Move{1, 10, 20});
        log.push(Say{2, "abc"});
        log.push(Quit{3, 4});
        log.edit(overload{
            [](Move& m) { m.dx = -10; },
            [](Say& s) { s.id = 22; s.text[1] = 'B'; },
            [](auto&) {},
        });
        int dx = 0, id = 0;
        std::string text;
        uint8_t code = 0;
        log.for_each(overload{
            [&](const Move& m) { dx = m.dx; },
            [&](const Say& s) { id = s.id; text = std::string(s.text.view()); },
            [&](const Quit& q) { code = q.code; },
            [](const Tick&) {},
        });
        CHECK(dx == -10 && id == 22 && text == "aBc" && code == 4);
    }

    // read_at: a record's offset is bytes() before it was pushed.
    {
        Log log;
        log.push(Tick{});
        std::size_t at = log.bytes();
        log.push(Say{5, "here"});
        log.push(Move{6, 0, 0});
        std::string got;
        log.read_at(at, overload{
            [&](const Say& s) { got = std::string(s.text.view()); },
            [](const auto&) { },
        });
        CHECK(got == "here");
    }

    // open: the last Text or Array grows in place, past many pages; fields after it are
    // written by close().
    {
        RecordBuf<Tick, Doc> rb;
        rb.push(Tick{});
        double expect = 0;
        {
            auto doc = rb.open(Doc{"numbers", 7, {1.0, 2.0}, -3});
            CHECK(doc.size() == 2);
            for (int i = 0; i < 100000; i++) {
                doc.append(i * 0.25);
                expect += i * 0.25;
            }
            CHECK(doc.size() == 100002);
            Doc d = doc.close();
            CHECK(d.values.size() == 100002 && d.after == -3 && d.title.view() == "numbers");
        }
        rb.push(Tick{});
        int docs = 0, ticks = 0;
        rb.for_each(overload{
            [&](const Doc& d) {
                docs++;
                double sum = 0;
                for (double v : d.values) sum += v;
                CHECK(sum == expect + 3.0);
                CHECK(d.before == 7 && d.after == -3 && d.title.view() == "numbers");
            },
            [&](const Tick&) { ticks++; },
        });
        CHECK(docs == 1 && ticks == 2);
    }

    // open closes itself at the end of its scope; a Text grows from a string_view.
    {
        Log log;
        {
            auto say = log.open(Say{9, "ab"});
            say.append("cd");
            say.append('e');
        }
        std::string text;
        log.for_each(overload{ [&](const Say& s) { text = std::string(s.text.view()); }, [](const auto&) {} });
        CHECK(text == "abcde");
    }

    // mark and truncate: drop what came after the mark, keep what came before.
    {
        Log log;
        log.push(Move{1, 0, 0});
        log.push(Tick{});
        auto m = log.mark();
        std::size_t kept = log.bytes();
        log.push(Say{2, "gone"});
        log.push(Quit{3, 0});
        log.truncate(m);
        CHECK(log.bytes() == kept);
        log.push(Quit{4, 1});
        std::string seen;
        log.for_each(overload{
            [&](const Tick&) { seen += "T"; },
            [&](const Move&) { seen += "M"; },
            [&](const Say&) { seen += "S"; },
            [&](const Quit& q) { seen += "Q" + std::to_string(q.id); },
        });
        CHECK(seen == "MTQ4");

        // Nested marks: truncating to the older one drops more; a mark can be reused.
        auto outer = log.mark();
        log.push(Tick{});
        auto inner = log.mark();
        log.push(Tick{});
        log.truncate(inner);
        log.push(Say{5, "x"});
        log.truncate(outer);
        CHECK(log.bytes() == kept + 6);
        log.push(Tick{});
        log.truncate(outer);
        CHECK(log.bytes() == kept + 6);

        // A mark on an empty buffer: truncate is a clear.
        Log other;
        auto start = other.mark();
        other.push(Tick{});
        other.truncate(start);
        CHECK(other.empty());
    }

    // Many records; a Text's chars stay where they are while the buffer grows.
    {
        Log log;
        Say first = log.push(Say{0, "first"});
        for (int i = 0; i < 1000000; i++) log.push(Move{i, 1, 1});
        CHECK(first.text.view() == "first");
        long long moves = 0;
        log.for_each(overload{ [&](const Move&) { moves++; }, [](const auto&) {} });
        CHECK(moves == 1000000);
        log.clear();
        CHECK(log.empty());
    }

    // Rule violations stop the program.
    CHECK(aborts([] {                                    // checked in release builds too
        Log log;
        log.push(Say{1, std::string(300, 'x')});         // 300 chars in a uint8_t length
    }));
    CHECK(aborts([] {
        Log log;
        auto m = log.mark();
        log.push(Tick{});
        log.clear();
        log.truncate(m);                                 // fine: the mark is at 0
        log.push(Tick{});
        auto later = log.mark();
        log.clear();
        log.truncate(later);                             // past the end
    }));
    CHECK(aborts([] {
        Log log;
        log.push(Tick{});
        log.read_at(1, [](const auto&) {});              // past the last record
    }));
    CHECK(aborts([] {
        Log log;
        auto say = log.open(Say{1, ""});
        log.for_each([](const auto&) {});                // reading while a record is open
    }));
    CHECK(aborts([] {
        Log log;
        auto say = log.open(Say{1, ""});
        (void)say.close();
        (void)say.close();                               // closed twice
    }));
#ifndef NDEBUG
    CHECK(aborts([] {
        Log log;
        auto say = log.open(Say{1, ""});
        log.push(Tick{});                                // pushing while a record is open
    }));
    CHECK(aborts([] {
        Log log;
        auto m1 = log.mark();
        log.push(Tick{});
        auto m2 = log.mark();                            // at 1
        log.truncate(m1);
        log.push(Say{1, "longer"});                      // byte 1 is now inside this record
        log.truncate(m2);
    }));
    CHECK(aborts([] {
        Log a, b;
        auto m = a.mark();
        b.truncate(m);                                   // another buffer's mark
    }));
#endif

    std::printf(failures ? "\n%d check(s) failed\n" : "\nall checks passed\n", failures);
    return failures ? 1 : 0;
}
