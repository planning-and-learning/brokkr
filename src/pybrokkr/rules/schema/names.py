# Copyright (C) 2026 Dominik Drexler
# SPDX-License-Identifier: GPL-3.0-or-later
"""The public names of docs/schema_rules.rst (S3.1), checked with libclang (``pybrokkr[fallbacks]``).

Each tracked header under ``include/`` that writes ``get_`` parses as a translation unit that includes it alone, with
the flags of the repository's compile database (pybrokkr.rules.schema.records.Database). A function, member function
or data member it declares whose name starts with ``get_`` is a finding where it is public: at namespace scope outside
an anonymous or a ``detail`` namespace, or a public member of classes that are public themselves. Only declarations of
the header count: a call (``std::get_if``) never does, nor a declaration of a header it includes.

    python -m pybrokkr.rules S3.1 [-C <repository>] [--compile-commands <file>]
"""

import re
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import clang.cindex as ci

from pybrokkr.rules.layout.files import Finding, tracked
from pybrokkr.rules.schema.records import Database, database, declared_in

PREFIX = "get_"
# A header that may declare such a name: it writes one
WRITES = re.compile(rf"\b{PREFIX}\w")
NAMED = {
    ci.CursorKind.FUNCTION_DECL,
    ci.CursorKind.FUNCTION_TEMPLATE,
    ci.CursorKind.CXX_METHOD,
    ci.CursorKind.FIELD_DECL,
}
SCOPES = {
    ci.CursorKind.NAMESPACE,
    ci.CursorKind.LINKAGE_SPEC,
    ci.CursorKind.STRUCT_DECL,
    ci.CursorKind.CLASS_DECL,
    ci.CursorKind.CLASS_TEMPLATE,
    ci.CursorKind.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION,
}
HIDDEN = {"PRIVATE", "PROTECTED"}  # the access specifiers by name: the stubs name PUBLIC alone


def hidden(scope: ci.Cursor) -> bool:
    """Whether the scope `scope` hides what it declares: an anonymous or ``detail`` namespace, a class not public."""
    if scope.kind == ci.CursorKind.NAMESPACE:
        return scope.spelling in {"", "detail"}
    return scope.access_specifier.name in HIDDEN


def public_names(cursor: ci.Cursor, header: Path) -> list[ci.Cursor]:
    """The declarations under `cursor`, written in `header`, that are public and named with the prefix get_."""
    found: list[ci.Cursor] = []
    for child in cursor.get_children():
        if not declared_in(child, header):
            continue
        if child.kind in SCOPES:
            if not hidden(child):
                found.extend(public_names(child, header))
        elif child.kind in NAMED and child.spelling.startswith(PREFIX) and child.access_specifier.name not in HIDDEN:
            found.append(child)
    return found


def header_findings(repository: Path, file: str, data: Database) -> list[Finding]:
    """What S3.1 does not allow of the names the header `file` declares; a header that does not parse is a finding."""
    path = (repository / file).resolve()
    unit, error = data.unit(path)
    if unit is None:
        return [Finding(file, f"does not parse: {error}")]
    found: dict[int, Finding] = {}
    for each in public_names(unit.cursor, path):
        line = each.location.line
        what = f"{each.spelling} has the prefix get_: a public name has none"
        found.setdefault(line, Finding(f"{file}:{line}", what))
    return list(found.values())


def check(repository: Path, compile_commands: Path, jobs: int | None = None) -> list[Finding]:
    """The findings of S3.1 in the tracked headers under `repository`'s include/, `jobs` headers parsed at once."""
    headers = [
        each
        for each in tracked(repository)
        if each.startswith("include/")
        and each.endswith(".hpp")
        and WRITES.search((repository / each).read_text(errors="replace"))
    ]
    data = database(repository, compile_commands)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        read = list(pool.map(header_findings, repeat(repository), headers, repeat(data)))
    return [finding for each in read for finding in each]
