# Copyright (C) 2026 Dominik Drexler
# SPDX-License-Identifier: AGPL-3.0-only
"""One command for every rule a check decides, whichever module checks it.

    python -m pybrokkr.rules <rule>... [-C <repository>] [--sources <file>] [--compile-commands <file>]
        [--collaborators <a,b,...>] [-j <jobs>]

A rule is selected by its ID (``L1.1``; a rule's ID selects its parts too: ``L1`` is L1.1 to L1.7), its name
(``layout-allowed-files``), the letter of its page (``L``: every rule
of the page that has a check), its class (``decidable``) or ``all``. A rule that needs the configured build (L1.7) reads
the targets' sources from ``--sources``, by default ``<repository>/build/brokkr/sources.txt``, where
``brokkr_add_rule_tests()`` writes them. A rule on the order of collaborators (C2.1) reads them from
``--collaborators``, by default ``[tool.brokkr] collaborators`` in ``<repository>/pyproject.toml``. Without them, a
rule named by its ID or name is an error, and one selected by a page, a class or ``all`` is reported as not checked.
Reports each finding as ``<repository>/<path>: <ID> (<name>): <what>`` and exits 1 where any is found.
"""

import argparse
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pybrokkr.rules.coding import functions
from pybrokkr.rules.include import cycles
from pybrokkr.rules.layout import files, registered
from pybrokkr.rules.schema import names, records
from pybrokkr.rules.template import type_lists


@dataclass(frozen=True)
class Inputs:
    """What a rule may need beyond the repository: the build's sources (L1.7), its compile database (S, C), its order.

    The order is that of the collaborators (C2.1), none where the repository lists none.
    """

    sources: set[Path]
    compile_commands: Path | None
    jobs: int
    collaborators: list[str] | None = None


@dataclass(frozen=True)
class Rule:
    """A rule of the docs that a check decides: its name, its class, its check, and the inputs it needs, if any."""

    name: str
    kind: str
    run: Callable[[Path, Inputs], list[files.Finding]]
    needs: tuple[str, ...] = ()


def _layout_rule(rule: str) -> Callable[[Path, Inputs], list[files.Finding]]:
    return lambda repository, _: files.check(repository, [rule])


def _schema_rule(rule: str) -> Callable[[Path, Inputs], list[files.Finding]]:
    def run(repository: Path, inputs: Inputs) -> list[files.Finding]:
        if inputs.compile_commands is None:
            message = f"{rule} needs a compile database"
            raise ValueError(message)
        return records.check(repository.resolve(), inputs.compile_commands.resolve(), inputs.jobs)[rule]

    return run


def _names(repository: Path, inputs: Inputs) -> list[files.Finding]:
    if inputs.compile_commands is None:
        message = "S3.1 needs a compile database"
        raise ValueError(message)
    return names.check(repository.resolve(), inputs.compile_commands.resolve(), inputs.jobs)


def _functions_rule(rule: str) -> Callable[[Path, Inputs], list[files.Finding]]:
    def run(repository: Path, inputs: Inputs) -> list[files.Finding]:
        if inputs.compile_commands is None:
            message = f"{rule} needs a compile database"
            raise ValueError(message)
        collaborators = inputs.collaborators
        if collaborators is None:
            if rule == "C2.1":
                message = "C2.1 needs the collaborators"
                raise ValueError(message)
            collaborators = []
        found = functions.check(repository.resolve(), inputs.compile_commands.resolve(), collaborators, inputs.jobs)
        return found[rule]

    return run


def _type_lists(repository: Path, inputs: Inputs) -> list[files.Finding]:
    if inputs.compile_commands is None:
        message = "T20 needs a compile database"
        raise ValueError(message)
    return type_lists.check(repository, inputs.compile_commands.resolve(), inputs.jobs)


RULES: dict[str, Rule] = {
    **{rule: Rule(name, "decidable", _layout_rule(rule)) for rule, (name, _) in files.RULES.items()},
    "L1.7": Rule(
        "layout-sources-built",
        "decidable",
        lambda repository, inputs: registered.check(repository, inputs.sources),
        ("sources",),
    ),
    "I4": Rule("include-no-cycles", "decidable", lambda repository, _: cycles.check(repository)),
    "S1": Rule("schema-record-data", "decidable", _schema_rule("S1"), ("compile commands",)),
    "S2": Rule("schema-record-builder", "decidable", _schema_rule("S2"), ("compile commands",)),
    "S3": Rule("schema-record-view", "decidable", _schema_rule("S3"), ("compile commands",)),
    "S3.1": Rule("schema-public-names", "decidable", _names, ("compile commands",)),
    "S4": Rule("schema-record-binding", "decidable", _schema_rule("S4"), ("compile commands",)),
    "S5": Rule("schema-value", "decidable", _schema_rule("S5"), ("compile commands",)),
    "C1.1": Rule("coding-no-type-suffix", "decidable", _functions_rule("C1.1"), ("compile commands",)),
    "C2.1": Rule(
        "coding-collaborator-order",
        "decidable",
        _functions_rule("C2.1"),
        ("compile commands", "collaborators"),
    ),
    "C2.2": Rule("coding-output-callback-last", "decidable", _functions_rule("C2.2"), ("compile commands",)),
    "T20": Rule("template-named-type-lists", "decidable", _type_lists, ("compile commands",)),
}


def selected(names: list[str]) -> list[str]:
    """The IDs `names` select, in the order of RULES; a name that selects no rule raises ValueError."""
    chosen: set[str] = set()
    for each in names:
        match = [
            rule
            for rule, info in RULES.items()
            if each in {"all", rule, info.name, info.kind}
            or rule.startswith(f"{each}.")
            or (re.fullmatch("[A-Z]", each) and rule[0] == each)
        ]
        if not match:
            message = f"{each}: no rule with a check has this ID, name, page letter or class"
            raise ValueError(message)
        chosen.update(match)
    return [rule for rule in RULES if rule in chosen]


def found(given: Path | None, repository: Path, defaults: list[str]) -> Path | None:
    """`given`, else the first of `defaults` (under `repository`) that exists; none where none does."""
    if given is not None:
        return given
    return next((repository / each for each in defaults if (repository / each).is_file()), None)


def main() -> int:
    """Report the findings of the rules selected in the repository; 1 where any is found."""
    parser = argparse.ArgumentParser(prog="python -m pybrokkr.rules", description=(__doc__ or "").partition("\n\n")[0])
    parser.add_argument("rules", nargs="+", help="IDs, names, page letters, classes, or all")
    parser.add_argument("-C", dest="repository", type=Path, default=Path(), help="the repository (default: here)")
    parser.add_argument("--sources", type=Path, help="the targets' sources (default: build/brokkr/sources.txt)")
    parser.add_argument("--compile-commands", type=Path, help="the compile database (default: under build/)")
    parser.add_argument("--collaborators", help="the collaborator types, in order, comma-separated (C2.1)")
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=os.cpu_count() or 1,
        help="files parsed at once (default: the number of cores)",
    )
    arguments = parser.parse_args()
    try:
        rules = selected(arguments.rules)
    except ValueError as error:
        parser.error(str(error))
    repository: Path = arguments.repository
    paths = {
        "sources": found(arguments.sources, repository, ["build/brokkr/sources.txt"]),
        "compile commands": found(
            arguments.compile_commands,
            repository,
            ["build/compile_commands.json", "build/peachycheck/compile_commands.json"],
        ),
    }
    collaborators = (
        [each for each in arguments.collaborators.split(",") if each]
        if arguments.collaborators is not None
        else functions.configured(repository)
    )
    present = {**{need: path is not None for need, path in paths.items()}, "collaborators": collaborators is not None}
    where = {"sources": "under build/", "compile commands": "under build/", "collaborators": "in pyproject.toml"}
    missing = {
        rule: next(need for need in RULES[rule].needs if not present[need])
        for rule in rules
        if not all(present[need] for need in RULES[rule].needs)
    }
    named = [rule for rule in missing if rule in arguments.rules or RULES[rule].name in arguments.rules]
    if named:
        need = missing[named[0]]
        if need == "collaborators":
            parser.error(f"{', '.join(named)}: needs the collaborators: none in pyproject.toml ([tool.brokkr])")
        parser.error(f"{', '.join(named)}: needs the {need} of a configured build: none under build/")
    sources = paths["sources"]
    inputs = Inputs(
        {Path(line).resolve() for line in sources.read_text().splitlines() if line} if sources else set[Path](),
        paths["compile commands"],
        arguments.jobs,
        collaborators,
    )
    count = 0
    for rule in rules:
        if rule in missing:
            sys.stdout.write(f"{rule} ({RULES[rule].name}): not checked, no {missing[rule]} {where[missing[rule]]}\n")
            continue
        for each in RULES[rule].run(repository, inputs):
            sys.stdout.write(f"{repository}/{each.path}: {rule} ({RULES[rule].name}): {each.rule}\n")
            count += 1
    checked = [rule for rule in rules if rule not in missing]
    sys.stdout.write(f"{repository}: {count} findings ({', '.join(checked)})\n")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
