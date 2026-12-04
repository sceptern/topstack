#pragma once

#include "topstack/stack_set.hpp"
#include <cstddef>
#include <topstack/stack.hpp>

#include <algorithm>
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

namespace topstack {

struct StackInfo {
    enum class Role {
        Plain,
        GrowBuf,
        Free,
    };
    int index;
    Role role;
    bool growing;
    const void* base;
    std::size_t used;
    std::size_t committed;
    std::size_t in_ram;
    bool in_ram_known;
    std::size_t reserved;
    std::size_t destructors;
};

struct Snapshot {
    struct Group {
        std::string  label;
        bool is_set;
        int made = 0;
        int lent = 0;
        std::vector<StackInfo> stacks;
    };
    std::vector<Group> groups;
};

inline std::string to_string(const Snapshot& snapshot);

class Inspector {
    public:
        Inspector() : default_set_(true) {}
        explicit Inspector(StackSet& set, std::string label = {}) { watch(set, std::move(label)); }
        explicit Inspector(Stack& stack, std::string label = {}) { watch(stack, std::move(label)); }

        Inspector(const Inspector&) = delete;
        Inspector& operator=(const Inspector&) = delete;

        void watch(StackSet& set, std::string label = {}) { add(&set, nullptr, std::move(label)); }
        void watch(Stack& stack, std::string label = {}) { add(nullptr, &stack, std::move(label)); }

        inline Snapshot snapshot() const;
        void report(std::FILE* out = stderr) const {
            std::fputs(to_string(snapshot()).c_str(), out);
        }

    private:
        struct Watched {
            StackSet* set;
            Stack* stack;
            std::string label;
        };
        bool default_set_ = false;
        std::vector<Watched> watched_;

        void add(StackSet* set, Stack* stack, std::string label) {
            for (Watched& w : watched_) {
                if (w.set == set && w.stack == stack) {
                    w.label = std::move(label);
                    return;
                }
            }
            watched_.push_back({set, stack, std::move(label)});
        }
};

namespace detail {

inline bool resident_bytes(const void* p, std::size_t bytes, std::size_t& out) {
    out = 0;
    #if defined(__linux__) || defined(__APPLE__) || defined(__FreeBSD__)
    const std::size_t page = os::page_size();
    #if defined(__linux__)
    unsigned char vec[4096];
    #else
    char vec[4096];
    #endif
    char* start = static_cast<char*>(const_cast<void*>(p));
    std::size_t pages_in_ram = 0;
    for (std::size_t done = 0; done < bytes; ) {
        std::size_t pages = std::min((bytes - done + page - 1) / page, sizeof vec);
        if (mincore(start + done, pages * page, vec) != 0) {
            return  false;
        }
        for (std::size_t i = 0; i < pages; ++i) {
            pages_in_ram += vec[i] & 1;
        }
        done += pages * page;
    }
    out = std::min(pages_in_ram * page, bytes);
    return true;
    #else
    (void)p; (void)bytes;
    return false;
    #endif
}

inline StackInfo stack_info(const Stack& s, int index, StackInfo::Role role) {
    StackInfo info{};
    info.index = index;
    info.role = role;
    info.growing = s.growing();
    info.base = s.base();
    info.used = s.used();
    info.committed = s.committed();
    info.in_ram_known = resident_bytes(s.base(), s.committed(), info.in_ram);
    info.reserved = s.reserved();
    info.destructors = s.note_count();
    return info;
}

inline Snapshot::Group set_group(const StackSet& set, std::string label) {
    Snapshot::Group g;
    g.label = std::move(label);
    g.is_set = true;
    g.made = set.created();
    g.lent = set.lent();
    for (int i = 0; i < StackSet::max_stacks; ++i) {
        if (const Stack* s = set.find(i)) {
            StackInfo::Role role = i == 0 ? StackInfo::Role::Plain
                : set.is_lent(i) ? StackInfo::Role::GrowBuf : StackInfo::Role::Free;
            g.stacks.push_back(stack_info(*s, i, role));
        }
    }
    return g;
}

inline std::string format_bytes(std::size_t n) {
    if (n == 0) return "0";
    char buf[32];
    if (n < 1024) {
        std::snprintf(buf, sizeof buf, "%zu B", n);
        return buf;
    }
    static const char* const units[] = {"KB", "MB", "GB", "TB"};
    double v = static_cast<double>(n) / 1024;
    int u = 0;
    while (v >= 1023.5 && u < 3) {
        v /= 1024;
        ++u;
    }
    std::snprintf(buf, sizeof buf, v < 9.95 ? "%.1f %s" : "%.0f %s", v, units[u]);
    return buf;
}

inline std::string format_count(std::size_t n) {
    std::string digits = std::to_string(n);
    std::string out;
    for (std::size_t i = 0; i < digits.size(); ++i) {
        if (i > 0 && (digits.size() - i) % 3 == 0) out += ',';
        out += digits[i];
    }
    return  out;
}

inline std::string stack_hint(const StackInfo& s) {
    constexpr std::size_t notable = std::size_t(1) << 20;
    std::string hint;
    auto add = [&](const std::string& h) {
        if (!hint.empty()) hint += "; ";
        hint += h;
    };
    if (s.growing && s.role == StackInfo::Role::GrowBuf) add("growing");
    if (s.in_ram_known) {
        if (s.role == StackInfo::Role::Free && s.in_ram >= notable) {
            add("free, but holds " + format_bytes(s.in_ram) + " of RAM");
        } else if (s.in_ram > s.used && s.in_ram - s.used >= notable) {
            add(format_bytes(s.in_ram - s.used) + " in RAM above what's in use");
        }
    }
    if (s.reserved && s.used >= s.reserved / 10 * 9) {
        add(std::to_string(s.used * 100 / s.reserved) + "% of the reserve used");
    }
    return hint;
}

inline const char* role_name(const StackInfo& s) {
    switch (s.role) {
        case StackInfo::Role::Plain:   return "plain";
        case StackInfo::Role::GrowBuf: return "GrowBuf";
        case StackInfo::Role::Free:    return "(free)";
    }
    return "?";
}

struct Totals {
    std::size_t used = 0, committed = 0, in_ram = 0;
    bool in_ram_known = true;
    void add(const StackInfo& s) {
        used += s.used;
        committed += s.committed;
        in_ram += s.in_ram;
        in_ram_known = in_ram_known && s.in_ram_known;
    }
};

inline void format_table(std::string& out, const std::vector<std::string>& names,
                         bool numeric, const std::vector<const StackInfo*>& rows,
                         bool& any_ram_hint, bool& any_unknown) {
    int w = 5;
    for (const std::string& n : names) w = std::max(w, static_cast<int>(n.size()));
    char line[512];
    std::snprintf(line, sizeof line, "%-*s  %-8s %10s %10s %10s %10s %12s  %s\n", w, "stack",
                  "role", "used", "committed", "in RAM", "reserved", "destructors", "hint");
    out += line;
    Totals t;
    for (std::size_t i = 0; i < rows.size(); ++i) {
        const StackInfo& s = *rows[i];
        t.add(s);
        std::string hint = stack_hint(s);
        any_ram_hint = any_ram_hint || hint.find("RAM") != std::string::npos;
        any_unknown = any_unknown || !s.in_ram_known;
        std::snprintf(line, sizeof line, "%*s  %-8s %10s %10s %10s %10s %12s",
                      numeric ? w : -w, names[i].c_str(), role_name(s),
                      format_bytes(s.used).c_str(), format_bytes(s.committed).c_str(),
                      s.in_ram_known ? format_bytes(s.in_ram).c_str() : "-",
                      format_bytes(s.reserved).c_str(), format_count(s.destructors).c_str());
        out += line;
        if (!hint.empty()) out += "  " + hint;
        out += '\n';
    }
    if (rows.size() > 1) {
        std::snprintf(line, sizeof line, "%-*s  %-8s %10s %10s %10s\n", w, "total", "",
                      format_bytes(t.used).c_str(), format_bytes(t.committed).c_str(),
                      t.in_ram_known ? format_bytes(t.in_ram).c_str() : "-");
        out += line;
    }
}

} // namespace detail

Snapshot Inspector::snapshot() const {
    Snapshot snap;
    StackSet* def = default_set_ ? detail::default_owner.set : nullptr;
    bool def_watched = false;
    for (const Watched& w : watched_) {
        def_watched = def_watched || (def && w.set == def);
    }
    if (default_set_ && !def_watched) {
        Snapshot::Group g;
        if (def) {
            g = detail::set_group(*def, "");
        } else {
            g.is_set = true;
        }
        g.label = "this thread's default StackSet";
        snap.groups.push_back(std::move(g));
    }
    for (const Watched& w : watched_) {
        if (w.set) {
            std::string label = !w.label.empty()      ? w.label
                              : w.set == def           ? "this thread's default StackSet"
                                                       : "StackSet";
            snap.groups.push_back(detail::set_group(*w.set, std::move(label)));
        } else {
            Snapshot::Group g;
            g.label = w.label;
            g.is_set = false;
            g.stacks.push_back(detail::stack_info(*w.stack, -1, StackInfo::Role::Plain));
            snap.groups.push_back(std::move(g));
        }
    }
    return snap;
}

inline std::string to_string(const Snapshot& snapshot) {
    std::string out = "topstack report\n";
    bool any_ram_hint = false;
    bool any_unknown = false;
    detail::Totals all;
    int tables = 0;

    for (const Snapshot::Group& g : snapshot.groups) {
        if (!g.is_set) continue;
        char line[256];
        std::snprintf(line, sizeof line, "\n%s: %d of %d stacks made, %d lent\n",
                      g.label.c_str(), g.made, StackSet::max_stacks, g.lent);
        out += line;
        if (g.stacks.empty()) continue;
        std::vector<std::string> names;
        std::vector<const StackInfo*> rows;
        for (const StackInfo& s : g.stacks) {
            names.push_back(std::to_string(s.index));
            rows.push_back(&s);
            all.add(s);
        }
        detail::format_table(out, names, true, rows, any_ram_hint, any_unknown);
        ++tables;
    }

    std::vector<std::string> names;
    std::vector<const StackInfo*> rows;
    for (const Snapshot::Group& g : snapshot.groups) {
        if (g.is_set) continue;
        for (const StackInfo& s : g.stacks) {
            names.push_back(g.label.empty() ? "-" : g.label);
            rows.push_back(&s);
            all.add(s);
        }
    }
    if (!rows.empty()) {
        out += "\nstacks watched on their own:\n";
        detail::format_table(out, names, false, rows, any_ram_hint, any_unknown);
        ++tables;
    }

    if (tables > 1) {
        out += "\nall watched stacks: " + detail::format_bytes(all.used) + " used, " +
               detail::format_bytes(all.committed) + " committed, " +
               (all.in_ram_known ? detail::format_bytes(all.in_ram) : std::string("-")) +
               " in RAM\n";
    }
    if (any_ram_hint) {
        out += "\nMemory freed by a rewind stays in RAM for the stack to reuse. It goes back to\n"
               "the OS when the stack is destroyed (for a StackSet's stacks, with the set).\n";
    }
    if (any_unknown) {
        out += "\nin RAM: this OS doesn't say which pages are in RAM.\n";
    }
    return out;
}


} // namespace topstack
