Files for `tests/runners/run_crossfile.py` (V46: certified calls across files).

- `h.hpp`, `h.cpp`: `reset()` empties a buffer; the header makes it an export.
- `use_ok.cpp`: calls `reset()`, then tests the index against the size: certified.
- `use_bad.cpp`: tests the index first, then calls `reset()` and reads: refused (Goose sees the
  buffer emptied in the other file).
- `g.hpp`, `a.cpp`: `grow()` and `pick()`, with a static helper `one()`.
- `uses_two.cpp`: calls both: certified. `clash.cpp`: has its own, different `one()`: refused.
- `defaults.hpp`, `defaults.cpp`: a header declaration with a default argument stays refused.
- `evil.cpp`: ordinary code calling `reset()` by its symbol name: the link is blocked.
- `main.cpp`: ordinary `main` that calls `run()`.
