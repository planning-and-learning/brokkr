# Copyright (C) 2026 Dominik Drexler
# SPDX-License-Identifier: GPL-3.0-or-later
"""pybrokkr.rules.schema.names on a small library: public names with and without the get_ prefix (S3.1)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("clang.cindex")
if shutil.which("clang++") is None:
    pytest.skip("needs clang++ for clang's own headers", allow_module_level=True)

from pybrokkr.rules.schema.names import check

# A header of another library, included: its names are not the repository's own.
OTHER = """#pragma once
namespace other { inline int get_value() { return 0; } }
"""
NAMED = """#pragma once
#include "other.hpp"
namespace lib {
int get_count();
template<typename T> T get_first(T value) { return value; }
struct Store {
    int get_size() const { return 0; }
    int get_cached = 0;
    int size() const { return other::get_value(); }  // a call: never a finding
private:
    int get_private() const { return 0; }
    struct Hidden { int get_inner() const { return 0; } };
};
class Sealed {
    int get_default_private() const { return 0; }
public:
    template<typename T> T get_as() const { return T {}; }
};
namespace detail { inline int get_helper() { return 0; } }
namespace { inline int get_local() { return 0; } }
}
"""
# Public names without the prefix, and get alone (a member template its callers name with arguments).
CLEAN = """#pragma once
namespace lib {
int count();
struct Clean {
    int size() const { return 0; }  // not get_size(): a comment declares nothing
    template<typename T> T get() const { return T {}; }
    int target_count() const { return 0; }  // get_ inside a name is no prefix
};
}
"""


def library(root: Path, headers: dict[str, str]) -> tuple[Path, Path]:
    """A git repository at `root` with `headers` under include/lib/ and a source, and its compile database."""
    git = shutil.which("git")
    assert git is not None
    subprocess.run([git, "init", "-q", str(root)], check=True)
    files = {**{f"include/lib/{name}": text for name, text in headers.items()}, "src/lib.cpp": "int main() {}\n"}
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    # The other library's header is not tracked: it lies elsewhere on the include path.
    (root / "external/other.hpp").parent.mkdir(parents=True)
    (root / "external/other.hpp").write_text(OTHER)
    subprocess.run([git, "-C", str(root), "add", "include", "src"], check=True)
    database = root / "compile_commands.json"
    command = f"clang++ -std=c++20 -I{root / 'include'} -I{root / 'external'} -c src/lib.cpp"
    database.write_text(json.dumps([{"directory": str(root), "file": "src/lib.cpp", "command": command}]))
    return root, database


def test_a_public_name_with_the_get_prefix_is_a_finding(tmp_path: Path) -> None:
    found = check(*library(tmp_path, {"named.hpp": NAMED}))
    assert {each.rule.split(" ", 1)[0] for each in found} == {
        "get_count",
        "get_first",
        "get_size",
        "get_cached",
        "get_as",
    }
    assert all(each.path.startswith("include/lib/named.hpp:") for each in found)


def test_public_names_without_the_prefix_have_no_findings(tmp_path: Path) -> None:
    assert check(*library(tmp_path, {"clean.hpp": CLEAN})) == []
