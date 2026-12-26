# Memory safety

topstack is a C++ library, so it can't make all of C++ memory safe. It gives three levels of
protection. The strongest is a machine-checked proof, for code written in a subset of C++
that the [verifier](verifier/README.md) accepts.

| Level | What you get | Applies to |
|---|---|---|
| 1. Design | Errors that can't happen by construction | Every program |
| 2. Runtime checks | Rule violations stop the program with a message, instead of corrupting memory | Every program; some checks only in debug builds |
| 3. Verifier | A proof that the code never faults, for every input | Code the verifier certifies |

## 1. By design

- **No freeing of single objects** (except `SlotPool` slots): memory is freed a whole `Scope`
  at a time, so there is no double free and no `free` of a wrong pointer.
- **Buffers never move.** A `GrowBuf` grows in place, so a pointer to an element stays valid
  for the buffer's whole life, as long as the element isn't truncated away.
- **Stack order.** A `Scope` frees, in one step, everything allocated on its stack since it
  was opened, and objects with destructors are destroyed then.
- **A reused `SlotPool` slot is always a valid value of its type**, as in Goose: a stale
  pointer to a freed slot reads whatever value is there now, never freed memory.

## 2. Runtime checks

Breaking one of [the rules](README.md#the-rules) stops the program through `rule_violation`
with a message saying what happened.

**Always on:**
- a `GrowBuf` growing when it isn't the top of its stack, or a rewind that would free part of
  a growing buffer;
- `truncate` past the end;
- a `Ref16` whose target is on another stack;
- `RecordBuf` misuse (`read_at` past the end, a stale mark, using a buffer while a record is
  open);
- a `SafePtr` used after its object was destroyed (generation counts);
- running out of a stack's reservation.

**Debug builds only** (without `NDEBUG`):
- `Ref`, `OptRef`, `Link8` and `Ref16` checks: a link read before it was set, set to null,
  pointing at itself, or out of reach (`TOPSTACK_CHECKED_REFS` keeps them in release builds);
- `SlotPool` index checks (`TOPSTACK_POOL_CHECKS=1` keeps them).

**Not checked at runtime:** indexing (`b[i]`) is not bounds-checked, as with `std::vector`, and
a raw pointer used after its `Scope` ended is not detected (AddressSanitizer doesn't know
about rewinds yet). Those are what the verifier proves instead.

## 3. The verifier

`verifier/` proves, for each certified function, that it **never faults** in a formal model of
TopStack, written in Coq, for every input. That rules out:

- **Out-of-range access:** an index into a `GrowBuf`, string literal, fixed array, pool,
  `Text` or `Array` field, outside its current size.
- **Use after lifetime:** memory used after its `Scope` ended, after a `truncate` or `clear`,
  or after its buffer was moved from or went out of scope.
- **Null and wrong pointers:** a pointer used without being known to be non-null; a link to
  another stack or another buffer; a non-null link left unset.
- **Stack-order violations:** growing a buffer that isn't the top of its stack, or a `Scope`
  freeing part of a live buffer.
- **Undefined arithmetic and values:** division by zero, implicit conversions that change a
  value, and scalars read before they are assigned. Signed `+ - *` wraps, since certified
  code is compiled with `-fwrapv`.

How it works: your code is parsed into a small language. A checker proved in Coq accepts it,
and prints it back as canonical C++, which must match your code on clang's AST. Each
function is then proved safe either by [Goose](https://github.com/aardappel/goose), whose
compiler checks the same memory model, or by a check proved directly in Coq.
[`verifier/README.md`](verifier/README.md) lists the subset and the exact conditions.

To use it, build through the launcher. In the default `strict` policy, a file that uses
topstack and isn't certified fails the build:

```sh
cmake -S . -B build -DCMAKE_CXX_COMPILER_LAUNCHER=$PWD/verifier/topstack_launcher.py
```

### What the proof rests on

The proof is about the model. The step from the model to the compiled program rests on a
small trusted base:
- the AST comparator (`verifier/astcmp.py`) and a few rules in `verifier/certify.py`, about
  650 lines of Python;
- the table of about 75 canonical C++ forms the checker prints, each assumed to mean what the
  model says;
- topstack's own implementation;
- Goose's checker, for functions proved by Goose (the direct Coq check needs no Goose);
- Coq and its extraction to OCaml, clang 18's parser, the C++ compiler, the OS and the
  hardware.

The comparator, the printed forms and topstack's implementation are tested against the model.
- **Differential tests** run thousands of random programs as C++, in the model and in Goose,
  and compare them.
- **A comparator fuzz** checks that every edit that changes a program's meaning is rejected.
- **Mutation tests** check that the differential tests catch seeded bugs in topstack.

Testing is evidence, not proof: neither C++ nor Goose has a formal semantics here to verify
them against.

### What it doesn't cover

- **Ordinary code:** code outside the certified subset, in the same file or in others. It is
  plain C++, checked only for staying out of the certified code's way. A memory bug there
  can still corrupt memory.
- **Threads:** the verifier covers `parallel_for`, `parallel_sum` and `update_all`: their tasks may
  read everything made before the call, write only the piece they were handed, and can't race.
  `Queue` and threads of your own aren't in the subset. Outside a parallel call, don't share
  topstack memory between threads.
- **Logic errors:** a stale pointer to a reused `SlotPool` slot reads another object's value
  (safe, but probably not what you meant; `SafePtr` stops instead).
- **Running out of memory or native stack:** allocation failure is handled by the checks
  certified code must write (`if (!b.push(x)) return;`); deep recursion stops at the stack's
  guard page.

## Tests

CI runs topstack's tests (`.github/workflows/test.yml`: normally, and with AddressSanitizer
and UndefinedBehaviorSanitizer) and the verifier's quick checks
(`.github/workflows/verifier.yml`). The Coq proofs and the long tests (differential tests,
comparator fuzz, mutation tests) are run before each verifier release; their latest results
are in [`verifier/README.md`](verifier/README.md#tests).
