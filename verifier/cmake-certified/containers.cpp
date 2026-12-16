#include <cstdint>
#include <cstdio>
#include <topstack/grow_buf.hpp>
#include <topstack/records.hpp>
#include <topstack/slot_pool.hpp>
#include <topstack/stack.hpp>

// V15: small integers, SlotPool and RecordBuf. A tiny game tick: entities live in a
// SlotPool (freed slots are reused), and what happens is logged in a RecordBuf of three
// kinds of record, then replayed.

struct Entity {
    std::int16_t x = 0;
    std::int16_t y = 0;
    std::uint8_t hp = 0;
    std::uint8_t team = 0;
};

struct Spawn {
    std::int32_t id = 0;
    std::uint8_t team = 0;
};
struct Hit {
    std::int32_t id = 0;
    std::uint8_t damage = 0;
};
struct Shout {
    std::int32_t id = 0;
    topstack::Text<std::uint8_t> text;
};

static std::int16_t step(std::int16_t pos, int dir) {
    int next = pos + dir;
    if (next > 1000) return 1000;
    if (next < -1000) return -1000;
    return static_cast<std::int16_t>(next);
}

void containers_demo(int n) {
    topstack::SlotPool<Entity> world;
    topstack::RecordBuf<Spawn, Hit, Shout> log;
    int alive = 0;
    for (int i = 0; i < n; i++) {
        Entity* e = world.make(Entity{static_cast<std::int16_t>(i), 0, 3, static_cast<std::uint8_t>(i % 2)});
        if (!e) return;
        int id = static_cast<int>(world.index_of(e));
        alive = alive + 1;
        log.push(Spawn{id, e->team});
        e->x = step(e->x, 7);
        e->y = step(e->y, -3);
        if (i % 3 == 1) {
            log.push(Hit{id, 3});
            log.push(Shout{id, "ouch"});
            world.free(e);
            alive = alive - 1;
        }
    }
    int spawns = 0;
    int damage = 0;
    int letters = 0;
    log.for_each(topstack::overload{
        [&](const Spawn& s) {
            spawns = spawns + 1;
        },
        [&](const Hit& h) {
            damage = damage + h.damage;
        },
        [&](const Shout& s) {
            for (int k = 0; k < 256; k++) {
                if (k < s.text.size()) {
                    if (s.text[k] == 'c') return;
                    letters = letters + 1;
                }
            }
        },
    });
    std::printf("containers_demo: %d alive, %d spawns, %d damage, %d letters before a c\n",
                alive, spawns, damage, letters);
}
