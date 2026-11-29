# Copyright (C) 2026 Dominik Drexler
# SPDX-License-Identifier: GPL-3.0-or-later
"""The functions of docs/coding_rules.rst (C1.1, C2.1, C2.2), checked with libclang (``pybrokkr[fallbacks]``).

Each tracked header under ``include/`` parses as a translation unit that includes it alone, with the flags of the
repository's compile database (pybrokkr.rules.schema.records.Database). Its public functions are checked: those it
declares at namespace scope outside an anonymous or a ``detail`` namespace, and the public member functions of public
classes (pybrokkr.rules.schema.names), each once, where it is first declared.

- C1.1: a function's name is ``<stem>_<word>``, where ``<word>`` is the snake_case of a class name its parameter's
  type writes (``ActionBinding``: ``action_binding``), or of that name without its last word where the word is a form
  (``Tag``, ``View``, ``Builder``, ``Data``: ``DeterministicTag``: ``deterministic``), and a function of the same
  scope that a header of the repository declares (one the header sees) is named ``<stem>``, or ``<stem>_<other>``
  with ``<other>`` such a word of its own parameters: a family of names, one per type. A name that is a template
  parameter of the function or of its class is no class name.
- C2.1: the parameters whose type names a collaborator (``[tool.brokkr] collaborators`` in the repository's
  ``pyproject.toml``, or ``--collaborators``) come in the order of that list, but for a free function's first
  parameter, its receiver, which comes first. A parameter's type names one where the
  type, without references, pointers and cv-qualifiers, as written or with its aliases resolved, and through one
  ``std::shared_ptr``, ``std::unique_ptr`` or ``std::reference_wrapper``, is a specialization of it or it itself.
- C2.2: no parameter follows an output parameter but an output, a callback, a defaulted parameter or a pack, and none
  follows a callback but a callback, a defaulted parameter or a pack. An output parameter is a non-const lvalue
  reference named ``out``, ``out_<what>`` or ``<what>_out``. A callback is a ``std::function``,
  ``std::move_only_function``, ``std::copyable_function`` or ``std::function_ref``, a pointer to a function, a
  parameter whose type is a template parameter constrained by ``std::invocable``, ``std::regular_invocable`` or
  ``std::predicate`` (``auto`` so constrained too), or a parameter named ``callback`` or ``<what>_callback``.
  Constructors are not checked.

    python -m pybrokkr.rules C1.1 C2.1 C2.2 [-C <repository>] [--compile-commands <file>] [--collaborators <a,b,...>]
"""

import re
import tomllib
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import repeat
from pathlib import Path

import clang.cindex as ci

from pybrokkr.rules.layout.files import Finding, tracked
from pybrokkr.rules.schema.names import HIDDEN, SCOPES, hidden
from pybrokkr.rules.schema.records import Database, database, declared_in

FUNCTIONS = {ci.CursorKind.FUNCTION_DECL, ci.CursorKind.FUNCTION_TEMPLATE, ci.CursorKind.CXX_METHOD}
CONSTRUCTORS = {ci.CursorKind.CONSTRUCTOR}
REFERENCES = {ci.TypeKind.LVALUEREFERENCE, ci.TypeKind.RVALUEREFERENCE, ci.TypeKind.POINTER}
FORMS = {"Tag", "View", "Builder", "Data"}
WRAPPERS = {"shared_ptr", "unique_ptr", "reference_wrapper"}
FUNCTION_TYPES = ("std::function<", "std::move_only_function<", "std::copyable_function<", "std::function_ref<")
CALLABLE_CONCEPTS = {"invocable", "regular_invocable", "predicate"}
CLASS_NAME = re.compile(r"\b[A-Z][A-Za-z0-9]*\b")
OUTERMOST = re.compile(r"^(?:(?:const|volatile|typename|struct|class)\s+)*((?:\w+::)*)(\w+)\s*(?:<(.*)>)?[\s\w]*$")
OUTPUT = re.compile(r"^(out|out_\w+|\w+_out)$")
CALLBACK = re.compile(r"^(callback|\w+_callback)$")


@dataclass(frozen=True)
class Parameter:
    """What C1.1 and C2 read of a parameter: its name, its line, and what it is."""

    name: str
    names: tuple[str, ...]  # the class names its type writes (C1.1)
    collaborator: int | None  # its collaborator's position in the list (C2.1)
    output: bool
    callback: bool
    defaulted: bool
    pack: bool


def snake(name: str) -> str:
    """`name` in snake_case: ``FFRPGHeuristic`` is ``ffrpg_heuristic``."""
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)).lower()


def words(name: str) -> set[str]:
    """The suffixes a parameter's class name `name` gives (C1.1): its snake_case, and without a form as last word."""
    found = {snake(name)}
    for form in FORMS:
        if name.endswith(form) and len(name) > len(form):
            found.add(snake(name.removesuffix(form)))
    return found


def decayed(kind: ci.Type) -> ci.Type:
    """`kind` without its references and pointers."""
    while kind.kind in REFERENCES:
        kind = kind.get_pointee()
    return kind


def first_argument(arguments: str) -> str:
    """The first of the template arguments `arguments`, split at its top-level comma."""
    depth = 0
    for position, character in enumerate(arguments):
        if character in "<(":
            depth += 1
        elif character in ">)":
            depth -= 1
        elif character == "," and depth == 0:
            return arguments[:position]
    return arguments


def named(spelling: str) -> str:
    """The class (template) a decayed type's spelling `spelling` names, through one std smart pointer or reference."""
    match = OUTERMOST.match(spelling.strip())
    if match is None:
        return ""
    if match[1] == "std::" and match[2] in WRAPPERS and match[3] is not None:
        inner = OUTERMOST.match(first_argument(match[3]).strip())
        return "" if inner is None else inner[2]
    return match[2]


def template_parameters(cursor: ci.Cursor) -> dict[str, ci.Cursor]:
    """The template type parameters of `cursor` and of the classes around it, by name."""
    found: dict[str, ci.Cursor] = {}
    scope: ci.Cursor | None = cursor
    while scope is not None and scope.kind != ci.CursorKind.TRANSLATION_UNIT:
        for child in scope.get_children():
            if child.kind == ci.CursorKind.TEMPLATE_TYPE_PARAMETER:
                found.setdefault(child.spelling, child)
        scope = scope.semantic_parent
    return found


def constrained_callable(tokens: list[str]) -> bool:
    """Whether the tokens `tokens` of a declaration constrain it by a callable concept (``std::invocable<...>``).

    A template parameter's tokens start at its concept's name (libclang leaves its ``std::`` out).
    """
    return any(token in CALLABLE_CONCEPTS for token in tokens)


def parameter(each: ci.Cursor, templates: dict[str, ci.Cursor], collaborators: list[str]) -> Parameter:
    """The parameter `each` of a function with the template parameters `templates`, read for C1.1 and C2."""
    tokens = [token.spelling for token in each.get_tokens()]
    written = decayed(each.type)
    spellings = [written.spelling, written.get_canonical().spelling]
    outer = [named(spelling) for spelling in spellings]
    collaborator = next((collaborators.index(name) for name in outer if name in collaborators), None)
    callable_template = outer[0] in templates and constrained_callable(
        [token.spelling for token in templates[outer[0]].get_tokens()],
    )
    callback = (
        any(spelling.removeprefix("const ").startswith(FUNCTION_TYPES) for spelling in spellings)
        or (each.type.kind == ci.TypeKind.POINTER and each.type.get_pointee().kind == ci.TypeKind.FUNCTIONPROTO)
        or callable_template
        or ("auto" in tokens and constrained_callable(tokens))
        or CALLBACK.match(each.spelling) is not None
    )
    output = (
        each.type.kind == ci.TypeKind.LVALUEREFERENCE
        and not each.type.get_pointee().spelling.startswith("const ")
        and OUTPUT.match(each.spelling) is not None
    )
    names = tuple(name for name in CLASS_NAME.findall(written.spelling) if name not in templates)
    return Parameter(each.spelling, names, collaborator, output, callback, "=" in tokens, "..." in tokens)


def parameters(function: ci.Cursor, collaborators: list[str]) -> list[Parameter]:
    """The parameters of `function`, in order."""
    templates = template_parameters(function)
    return [
        parameter(child, templates, collaborators)
        for child in function.get_children()
        if child.kind == ci.CursorKind.PARM_DECL
    ]


def public_functions(cursor: ci.Cursor, own: Callable[[ci.Cursor], bool]) -> list[ci.Cursor]:
    """The public functions and constructors under `cursor` written where `own` holds."""
    found: list[ci.Cursor] = []
    for child in cursor.get_children():
        if not own(child):
            continue
        if child.kind in SCOPES:
            if not hidden(child):
                found.extend(public_functions(child, own))
        elif child.kind in FUNCTIONS | CONSTRUCTORS and child.access_specifier.name not in HIDDEN:
            found.append(child)
    return found


def scope_of(function: ci.Cursor) -> str:
    """The scope `function` is declared in, the same in every header that reopens it."""
    parent = function.semantic_parent
    return "" if parent is None else parent.get_usr() or parent.spelling


def type_words(given: list[Parameter]) -> set[str]:
    """The suffixes the types of the parameters `given` name (C1.1)."""
    return {word for each in given for name in each.names for word in words(name)}


def families(unit: ci.TranslationUnit, include: Path) -> dict[tuple[str, str], set[str]]:
    """The functions of the repository's headers (under `include`) the header `unit` sees.

    By scope and name: the suffixes their parameters' types name.
    """

    def own(each: ci.Cursor) -> bool:
        return each.location.file is not None and Path(each.location.file.name).is_relative_to(include)

    found: dict[tuple[str, str], set[str]] = {}
    for function in public_functions(unit.cursor, own):
        if function.kind in FUNCTIONS:
            key = (scope_of(function), function.spelling)
            found.setdefault(key, set()).update(type_words(parameters(function, [])))
    return found


def suffixed(function: ci.Cursor, given: list[Parameter], seen: dict[tuple[str, str], set[str]]) -> str | None:
    """What C1.1 finds of `function`'s name: a suffix that names a parameter's type, beside a sibling.

    A sibling is a function of the same scope named the stem alone, or the stem with another suffix that names a
    type of its own parameters.
    """
    scope = scope_of(function)
    for each in given:
        for name in each.names:
            for word in sorted(words(name)):
                stem = function.spelling.removesuffix(f"_{word}")
                if stem in {function.spelling, ""}:
                    continue
                siblings = sorted(
                    other
                    for (where, other), named_words in seen.items()
                    if where == scope
                    and other != function.spelling
                    and (other == stem or any(other == f"{stem}_{each_word}" for each_word in named_words - {word}))
                )
                if siblings:
                    return (
                        f"{function.spelling} ends in _{word}, which names the type {name} of its parameter "
                        f"{each.name}, beside {', '.join(siblings)}: one name for every type, no suffix per type"
                    )
    return None


def misordered(function: ci.Cursor, given: list[Parameter], collaborators: list[str]) -> str | None:
    """What C2.1 finds of `function`'s parameters: a collaborator after one that comes later in the list.

    A free function's first parameter, where it is a collaborator, is its receiver (the object it would be a member
    of), which comes first whatever its place in the list; a member's receiver is its object.
    """
    member = function.semantic_parent is not None and function.semantic_parent.kind in SCOPES - {
        ci.CursorKind.NAMESPACE,
        ci.CursorKind.LINKAGE_SPEC,
    }
    rest = given if member or not given or given[0].collaborator is None else given[1:]
    latest: Parameter | None = None
    for each in rest:
        if each.collaborator is None:
            continue
        if latest is not None and latest.collaborator is not None and each.collaborator < latest.collaborator:
            return (
                f"{function.spelling}: {each.name} ({collaborators[each.collaborator]}) after {latest.name} "
                f"({collaborators[latest.collaborator]}): collaborators come in the order {', '.join(collaborators)}"
            )
        latest = each
    return None


def not_last(function: ci.Cursor, given: list[Parameter]) -> str | None:
    """What C2.2 finds of `function`'s parameters: an output or a callback that is not last."""
    for position, each in enumerate(given):
        if not (each.output or each.callback):
            continue
        what = "callback" if each.callback else "output parameter"
        for later in given[position + 1 :]:
            allowed = later.callback or (later.output and not each.callback) or later.defaulted or later.pack
            if not allowed:
                return (
                    f"{function.spelling}: {later.name} after the {what} {each.name}: an output parameter comes last, "
                    "then a callback"
                )
    return None


def header_findings(repository: Path, file: str, data: Database, collaborators: list[str]) -> dict[str, list[Finding]]:
    """The findings of C1.1, C2.1 and C2.2 in the header `file`; a header that does not parse is a finding of each."""
    path = (repository / file).resolve()
    unit, error = data.unit(path)
    if unit is None:
        return {rule: [Finding(file, f"does not parse: {error}")] for rule in ("C1.1", "C2.1", "C2.2")}
    found: dict[str, dict[tuple[str, str], Finding]] = {"C1.1": {}, "C2.1": {}, "C2.2": {}}
    seen = families(unit, (repository / "include").resolve())

    def own(each: ci.Cursor) -> bool:
        return declared_in(each, path)

    for function in public_functions(unit.cursor, own):
        # Each function once, where it is first declared: the declarations come in the header's order, and a
        # declaration and its definition share their USR
        line = function.location.line
        given = parameters(function, collaborators)
        constructor = function.kind in CONSTRUCTORS
        checks = {
            "C1.1": None if constructor else suffixed(function, given, seen),
            "C2.1": misordered(function, given, collaborators),
            "C2.2": None if constructor else not_last(function, given),
        }
        for rule, what in checks.items():
            if what is not None:
                found[rule].setdefault((function.get_usr(), what), Finding(f"{file}:{line}", what))
    return {rule: list(each.values()) for rule, each in found.items()}


def configured(repository: Path) -> list[str] | None:
    """The collaborators `repository` lists (``[tool.brokkr] collaborators`` in its pyproject.toml), if it does."""
    project = repository / "pyproject.toml"
    if not project.is_file():
        return None
    listed = tomllib.loads(project.read_text()).get("tool", {}).get("brokkr", {}).get("collaborators")
    return None if listed is None else [str(each) for each in listed]


def check(
    repository: Path,
    compile_commands: Path,
    collaborators: list[str],
    jobs: int | None = None,
) -> dict[str, list[Finding]]:
    """The findings of C1.1, C2.1 and C2.2 in the tracked headers under `repository`'s include/, by rule."""
    # A tracked header removed from the working tree has nothing to check
    headers = [
        each
        for each in tracked(repository)
        if each.startswith("include/") and each.endswith(".hpp") and (repository / each).is_file()
    ]
    data = database(repository, compile_commands)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        read = list(pool.map(header_findings, repeat(repository), headers, repeat(data), repeat(collaborators)))
    return {rule: [finding for each in read for finding in each[rule]] for rule in ("C1.1", "C2.1", "C2.2")}
