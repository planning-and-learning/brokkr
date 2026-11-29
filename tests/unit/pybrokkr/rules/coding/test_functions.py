# Copyright (C) 2026 Dominik Drexler
# SPDX-License-Identifier: GPL-3.0-or-later
"""pybrokkr.rules.coding.functions on a small library: per-type suffixes, collaborators, outputs and callbacks.

The rules are C1.1, C2.1 and C2.2.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("clang.cindex")
if shutil.which("clang++") is None:
    pytest.skip("needs clang++ for clang's own headers", allow_module_level=True)

from pybrokkr.rules.coding.functions import check, configured
from pybrokkr.rules.layout.files import Finding

COLLABORATORS = ["Generator", "Repository", "Evaluator"]
TYPES = """#pragma once
#include <concepts>
#include <functional>
#include <memory>
namespace lib {
struct DeterministicTag {};
struct NondeterministicTag {};
struct State {};
struct Cost {};
struct Node {};
struct NodeView {};
struct ActionBinding {};
struct Generator {};
struct Repository {};
struct Evaluator {};
using RepositoryPtr = std::shared_ptr<Repository>;
}
"""
FOUND = """#pragma once
#include "types.hpp"
namespace lib {
// A family of names, one per type: each beside a sibling
int successors_deterministic(DeterministicTag tag, const Node& node);
int successors_nondeterministic(NondeterministicTag tag, const Node& node);
int insert_action_binding(Repository& repository, const ActionBinding& binding);
int insert(Repository& repository, const State& state);
int find_node(Repository& repository, NodeView node);
int find_state(Repository& repository, const State& state);
int expand(const Node& node, Evaluator& evaluator, Generator& generator);
int expand_shared(const Node& node, RepositoryPtr repository, const Generator& generator);
struct Search {
    int run(Repository& repository, Generator& generator);
};
int collect(const Node& node, int& out, int limit);
int visit(const Node& node, const std::function<void(Node)>& callback, Repository& repository);
template<std::invocable<Node> F> int each(F visit, const Node& node);
int emit(const Node& node, const std::function<void(Node)>& on_node, int& out);
}
"""
CLEAN = """#pragma once
#include "types.hpp"
namespace lib {
int successors(DeterministicTag tag, const Node& node);
int insert(Repository& repository, const ActionBinding& binding);
int find(Repository& repository, NodeView node);
// The receiver first, then the data, then the other collaborators in order
int extend(Evaluator& evaluator, const Node& node, Generator& generator, Repository& repository);
int expand(Generator& generator, const Node& node, RepositoryPtr repository, Evaluator& evaluator, bool insert = true);
int ground_ground(int ground);  // no type of a parameter is named
int set_cost(Cost cost);  // a suffix that names a type, but no sibling: the name of what it sets
int make_cost(Cost cost);  // a sibling of another stem
struct Search {
    explicit Search(Generator& generator, Repository& repository);
    int run(Generator& generator, Repository& repository);
};
int collect(const Node& node, int limit, int& out, const std::function<void(Node)>& callback);
int visit(const Node& node, const std::function<void(Node)>& callback, int limit = 0);
template<std::invocable<Node> F> int each(const Node& node, F visit);
int update(Node& node, int limit);  // a non-const reference not named out is no output
template<typename... Args> int forward(const std::function<void(Node)>& callback, Args&&... args);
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
    subprocess.run([git, "-C", str(root), "add", "include", "src"], check=True)
    database = root / "compile_commands.json"
    command = f"clang++ -std=c++20 -I{root / 'include' / 'lib'} -c src/lib.cpp"
    database.write_text(json.dumps([{"directory": str(root), "file": "src/lib.cpp", "command": command}]))
    return root, database


def functions_of(findings: list[Finding]) -> set[str]:
    """The names of the functions `findings` report, as each message starts."""
    return {each.rule.split(" ", 1)[0].removesuffix(":") for each in findings}


def test_suffixes_misordered_collaborators_and_late_outputs_and_callbacks_are_findings(tmp_path: Path) -> None:
    found = check(*library(tmp_path, {"types.hpp": TYPES, "found.hpp": FOUND}), COLLABORATORS)
    assert functions_of(found["C1.1"]) == {
        "successors_deterministic",
        "successors_nondeterministic",
        "insert_action_binding",
        "find_node",
        "find_state",
    }
    assert functions_of(found["C2.1"]) == {"expand", "expand_shared", "run"}
    assert functions_of(found["C2.2"]) == {"collect", "visit", "each", "emit"}
    assert all(each.path.startswith("include/lib/found.hpp:") for rule in found.values() for each in rule)


def test_one_name_ordered_collaborators_and_outputs_and_callbacks_last_have_no_findings(tmp_path: Path) -> None:
    found = check(*library(tmp_path, {"types.hpp": TYPES, "clean.hpp": CLEAN}), COLLABORATORS)
    assert found == {"C1.1": [], "C2.1": [], "C2.2": []}


def test_the_collaborators_are_read_from_pyproject(tmp_path: Path) -> None:
    assert configured(tmp_path) is None
    (tmp_path / "pyproject.toml").write_text('[tool.brokkr]\ncollaborators = ["Generator", "Repository"]\n')
    assert configured(tmp_path) == ["Generator", "Repository"]
