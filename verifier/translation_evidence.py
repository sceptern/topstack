"""Bounded data format for independently replaying certified translations."""

import hashlib
import json
from pathlib import Path
import re

VERSION = "topstack.translation.v18"
ISLAND_VERSION = "topstack.translation.v18.islands"
SIZE_LIMIT = 1024 * 1024
IDENTIFIER = re.compile(r"(?!.*__)(?!_[A-Z])[A-Za-z_][A-Za-z_0-9]{0,255}\Z")
INTEGER = re.compile(r"-?(?:0|[1-9][0-9]{0,19})\Z")
SITE = re.compile(r"(?:0|[1-9][0-9]{0,8})\Z")
DECIMAL = re.compile(r"-?[0-9]{1,90}\.[0-9]{1,90}(?:e[-+]?[0-9]{1,8})?\Z")
STRING_CODES = {str(code) for code in range(32, 127) if chr(code) not in {'"', "\\", "?"}}
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class EvidenceError(ValueError):
    pass


def digest(value):
    return hashlib.sha256(value).hexdigest()


def runtime_inputs(source, flags, headers):
    # Artifact output flags cannot affect the checked program. Preserve all
    # other flags in order, including the complete include search arguments.
    relevant = [f for f in flags if f not in ("-c", "-MD", "-MMD")
                and not f.startswith(("-o", "-MF", "-MT"))]
    dependencies = sorted([kind, path.name, digest(path.read_bytes())]
                          for path, kind in headers.items() if kind != "system")
    return {"source": digest(source.read_bytes()), "flags": relevant, "headers": dependencies}


def model_tree(program):
    """Parse the bounded, data-only representation of a claimed surface model."""
    if not isinstance(program, str) or not program.isascii() or len(program) > SIZE_LIMIT:
        raise EvidenceError("translation program must be bounded ASCII")
    tokens = re.findall(r"[()]|[^()\t\n\r ]+", program)
    stack = [[]]
    for token in tokens:
        if token == "(":
            if len(stack) >= 128:
                raise EvidenceError("translation program is too deeply nested")
            stack.append([])
        elif token == ")":
            if len(stack) == 1:
                raise EvidenceError("unexpected closing parenthesis")
            node = stack.pop()
            stack[-1].append(node)
        elif token == "@" or INTEGER.fullmatch(token) or DECIMAL.fullmatch(token) or all(
            IDENTIFIER.fullmatch(part) for part in token.split(".")
        ):
            stack[-1].append(token)
        else:
            raise EvidenceError(f"unsupported atom in translation witness: {token[:50]!r}")
    if len(stack) != 1 or len(stack[0]) != 1:
        raise EvidenceError("expected one complete translation program")
    node, = stack[0]
    if not isinstance(node, list) or len(node) != 3 or node[0] != "file":
        raise EvidenceError("expected a translation file")
    _, structs, functions = node
    if not isinstance(structs, list) or structs[:1] != ["structs"]:
        raise EvidenceError("translation file has no structure section")
    if not isinstance(functions, list) or functions[:1] != ["fns"] or len(functions) < 2:
        raise EvidenceError("translation program has no functions")
    return structs[1:], functions[1:]


def witness_symbols(program, island_ids=()):
    """Return the structure names and function witnesses without C++ lowering."""
    structs, functions = model_tree(program)

    def declaration_name(decl, tag, minimum):
        if not isinstance(decl, list) or len(decl) < minimum or decl[0] != tag \
                or not isinstance(decl[1], str) or not IDENTIFIER.fullmatch(decl[1]):
            raise EvidenceError(f"invalid {tag} declaration in translation program")
        return decl[1]

    islands = set()

    def check_body(body, owner):
        sites = set()
        pending = [body]
        while pending:
            value = pending.pop()
            if not isinstance(value, list):
                if DECIMAL.fullmatch(value):
                    raise EvidenceError("floating literal outside a typed flt form")
                continue
            tag = value[0] if value and isinstance(value[0], str) else None
            if tag == "island":
                if len(value) != 4 or not isinstance(value[1], str) or not SITE.fullmatch(value[1]):
                    raise EvidenceError("invalid island form in translation witness")
                key = int(value[1])
                if key in islands:
                    raise EvidenceError("duplicate island ID in translation witness")
                for heading, part in zip(("decls", "outs"), value[2:], strict=True):
                    if not isinstance(part, list) or part[:1] != [heading] or any(
                        not isinstance(name, str) or not IDENTIFIER.fullmatch(name) for name in part[1:]
                    ) or len(set(part[1:])) != len(part[1:]):
                        raise EvidenceError(f"invalid island {heading}")
                islands.add(key)
                continue
            if tag == "flt":
                if len(value) != 3 or value[1] not in ("32", "64") \
                        or not isinstance(value[2], str) or not DECIMAL.fullmatch(value[2]):
                    raise EvidenceError("invalid typed floating literal")
                continue
            if tag == "lit":
                if len(value) < 2 or not isinstance(value[1], str) or not IDENTIFIER.fullmatch(value[1]) or any(
                    not isinstance(code, str) or code not in STRING_CODES for code in value[2:]
                ):
                    raise EvidenceError("invalid string literal bytes in translation witness")
                continue
            if tag in ("xcall", "call"):
                site = value[1] if len(value) > 1 else None
                if not isinstance(site, str) or not SITE.fullmatch(site) or site in sites:
                    raise EvidenceError(f"invalid or duplicate call site in {owner!r}")
                sites.add(site)
            pending.extend(value)
    records = set()
    for decl in structs:
        name = declaration_name(decl, "struct", 3)
        if name in records:
            raise EvidenceError(f"duplicate structure witness {name!r}")
        records.add(name)
        seen = set()
        for part in decl[2:]:
            key = part[0] if isinstance(part, list) and part and isinstance(part[0], str) else None
            if key not in {"fields", "ctor", "dtor", "methods"} or key in seen:
                raise EvidenceError(f"invalid or duplicate structure section in {name!r}")
            seen.add(key)
            if key in {"ctor", "methods"}:
                if key == "ctor" and len(part) != 2:
                    raise EvidenceError(f"invalid constructor in {name!r}")
                for method in part[1:]:
                    member = declaration_name(method, "fn", 5)
                    check_body(method, f"{name}::{member}")
            else:
                check_body(part, name)
        if "fields" not in seen:
            raise EvidenceError(f"structure witness {name!r} has no field section")

    roots = {}
    for fn in functions:
        name = declaration_name(fn, "fn", 5)
        if name in roots:
            raise EvidenceError(f"duplicate function witness {name!r}")
        check_body(fn, name)
        roots[name] = fn[2] == "root"
    if islands != set(island_ids):
        raise EvidenceError("translation witness and source spans cover different islands")
    return records, roots


def model_functions(program):
    return witness_symbols(program)[1]


def unique_fields(fields):
    out = {}
    for key, value in fields:
        if key in out:
            raise EvidenceError(f"duplicate certificate field {key!r}")
        out[key] = value
    return out


def island_spans(cert):
    if cert.get("format") == VERSION and "islands" not in cert:
        return {}
    data = cert.get("islands")
    if cert.get("format") != ISLAND_VERSION or not isinstance(data, list) or not data:
        raise EvidenceError("invalid island span section")
    spans = {}
    for row in data:
        if not isinstance(row, list) or len(row) != 3 or any(type(value) is not int for value in row):
            raise EvidenceError("island spans must be integer triples")
        key, begin, end = row
        if not 0 <= key < 10**9 or key in spans or not 0 <= begin < end:
            raise EvidenceError("invalid or duplicate island span")
        spans[key] = (begin, end)
    ordered = sorted(spans.values())
    if any(left[1] > right[0] for left, right in zip(ordered, ordered[1:])):
        raise EvidenceError("overlapping island spans")
    return spans


def read_certificate(path):
    if path.stat().st_size > SIZE_LIMIT:
        raise EvidenceError("translation certificate is too large")
    cert = json.loads(path.read_text(), object_pairs_hook=unique_fields)
    if not isinstance(cert, dict) or cert.get("format") not in (VERSION, ISLAND_VERSION):
        raise EvidenceError("unrecognized translation certificate format")
    fields = {"format", "inputs", "program", "canonical", "goose"}
    if set(cert) != (fields | {"islands"} if cert["format"] == ISLAND_VERSION else fields):
        raise EvidenceError("unrecognized translation certificate format")
    for kind in ("canonical", "goose"):
        if not isinstance(cert[kind], str) or not SHA256.fullmatch(cert[kind]):
            raise EvidenceError(f"invalid {kind} digest")
    witness_symbols(cert["program"], island_spans(cert))
    return cert


def write_certificate(path: Path, inputs, program, canonical: bytes, goose: bytes, islands=()):
    data = {"format": VERSION, "inputs": inputs, "program": program,
            "canonical": digest(canonical), "goose": digest(goose)}
    if islands:
        data.update(format=ISLAND_VERSION, islands=[list(span) for span in islands])
    witness_symbols(program, island_spans(data))
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if len(payload.encode()) > SIZE_LIMIT:
        raise EvidenceError("translation certificate is too large")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as output:
        output.write(payload)
