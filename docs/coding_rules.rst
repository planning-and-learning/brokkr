Coding
======

Every repository checks its code with `peachycheck <https://github.com/drexlerd/peachycheck>`__, locally, in the
agents' hooks and in CI, with the linters its ``peachycheck.yml`` enables. Two rules hold for every linter:

- **Finding-free.** Every finding fails the check; there is no baseline. On a pull request the changed files count, on
  ``main`` every file.
- **Every rule is on, except where a rule is wrong for any code, not just for today's.** Each exception stands in the
  linter's configuration file with its reason. The configuration files of a repository are authoritative; this page
  states what they share.

Python
------

``ruff.toml`` selects every ruff rule (``select = ["ALL"]``) with a line length of 120, and ``ruff format`` formats
the code. The exceptions:

.. list-table::
   :header-rows: 1

   * - Rule
     - Reason
   * - ``COM812``
     - Trailing commas are the formatter's; ruff's documentation lists the rule as conflicting with it.
   * - ``TRY003``
     - Messages say what failed where it is raised; a class per message would only move the text.
   * - ``S603``
     - Fires on every subprocess call, though they pass fixed argument lists and no shell.
   * - ``TC001``, ``TC002``, ``TC003``
     - Imports used only in annotations stay ordinary imports, so every name a module annotates is also there at
       runtime.

Beyond the rule selection:

- Docstrings follow the Google Python Style Guide.
- Imports are absolute; relative imports are banned.
- ``typing.TYPE_CHECKING`` is banned: import at module level instead; the modules have no import cycles to break.
- Tests may use ``assert``, literal values and undocumented test functions, and their folders are not packages
  (``S101``, ``PLR2004``, ``D1``, ``FBT001``, ``C901``, ``PLR0912``, ``PLR0915``, ``INP001``).
- Command-line entry points may print (``T201``).

``pyrightconfig.json`` checks the sources and the tests in ``strict`` mode for Python 3.11, with the reports that
strict mode leaves off or as warnings raised to errors (missing imports and stubs, unknown types, implicit overrides,
unused imports and variables, unnecessary ``type: ignore`` comments, unreachable code, import cycles, deprecated
names). pyright resolves imports in the repository's ``.venv``, so the package is installed there first.

C++ core
--------

The library, its tests and its benchmarks; the bindings add the rules under `nanobind`_.

- **Data structures.** `urd <https://planning-and-learning.github.io/urd/>`__ provides the central data structures,
  chosen by the properties a request states (what the data is and how it is used). Reuse the data structures from
  there as much as possible.
- **Derived operations.** A generic interface has a small set of primitives, which every implementation provides, and
  derived operations with a default written from the primitives. An implementation overrides a derived operation only
  where it is faster by a complexity class or by word-parallelism, and the default is the reference its tests compare
  against. A derived operation is added only when an algorithm needs it and some implementation overrides it that
  way. Code that depends on the fast version states the cost it requires, so that it does not compile against the
  default.
- **No silent fallbacks.** A fallback is code that detects that something it needs does not hold (a capability, a
  successful result, a value) and proceeds without reporting it: it discards what failed or manufactures a value in its
  place. What fails, fails loudly: a compile error where a type lacks what it needs, an exception where an operation
  fails, a signal in the result type (``std::optional``, a ``bool``, an iterator to the end) where absence is part of
  the contract. Three shapes are always fallbacks, since their failure path has no code of its own, and
  ``python -m pybrokkr.rules.coding.fallbacks --compile-commands build/compile_commands.json`` reports them:

  - ``if constexpr (requires ...) S`` without ``else``, the ``requires`` not negated and ``S`` not leaving: where the
    type lacks it, nothing happens;
  - a ``catch`` with an empty handler: where the operation fails, execution goes on;
  - ``value_or(v)``: where the value is missing, ``v`` takes its place.

  An *alternative* is no fallback: it meets the same contract another way (a derived operation's default, a dispatch
  on the representation). Write it as an overload constrained by a named concept, or with an ``else`` of its own,
  never as a bare skip. Dispatch on what a type offers only through named concepts (``urd::bidirectional_graph``), not
  inline ``requires`` expressions, and assert the concept on every type meant to model it, so that a renamed member is
  a compile error rather than a missing feature. Say *empty*, not *absent*: where there is nothing (a graph without
  data, a storage without a parameter), use a type with one value (``std::monostate``; regular void, P0146) rather
  than ``void``, so that generic code never asks whether there is something. A value of such a type may be left out,
  since nothing is lost.

  The terms come from the literature on error hiding: J. Shore, `Fail Fast
  <https://martinfowler.com/ieeeSoftware/failFast.pdf>`__ (IEEE Software, 2004); M. Rinard et al., `Failure-Oblivious
  Computing <https://www.usenix.org/legacy/events/osdi04/tech/full_papers/rinard/rinard_html/paper.html>`__ (OSDI
  2004), which discards and manufactures on purpose; D. Yuan et al., `Simple Testing Can Prevent Most Critical
  Failures <https://www.usenix.org/conference/osdi14/technical-sessions/presentation/yuan>`__ (OSDI 2014), on empty
  and log-only handlers.

``.clang-format`` formats all C++ code: Allman braces, an indent of 4 spaces, 160 columns, pointers and references
aligned left (``T* p``), no bin-packing of arguments or parameters, includes sorted and regrouped.

``.clang-tidy`` turns on every ``bugprone``, ``cppcoreguidelines`` and ``performance`` check, the static analyzer
(``clang-analyzer``) and ``concurrency``. From the other families it takes the checks that find defects rather than
enforce a style: include cycles, redundant expressions, external linkage of file-local functions, discarded results,
C-style casts, declarations whose parameter names differ from the definition, non-inline definitions in headers,
ignored C return values, dead code (unused declarations and parameters, redundant declarations and casts, member
functions that could be const) and the modern forms that rule out a defect class (``override``, ``nullptr``,
``make_unique``, deleted and defaulted members, misleading identifiers and indentation).

The exceptions, in the repositories that need them:

.. list-table::
   :header-rows: 1

   * - Check
     - Reason
   * - ``cppcoreguidelines-pro-bounds-avoid-unchecked-container-access``,
       ``cppcoreguidelines-pro-bounds-constant-array-index``
     - The only fix, ``.at()``, puts a bounds check into hot loops. Debug builds check those bounds instead: they
       define ``_GLIBCXX_ASSERTIONS``, so ``operator[]`` of ``std::vector``, ``std::array`` and ``std::span`` asserts
       its index there, at no cost in Release.
   * - ``bugprone-std-namespace-modification``
     - ``std::ranges::enable_borrowed_range`` must be specialized in ``std``.
   * - ``bugprone-easily-swappable-parameters``
     - A heuristic without a clear fix.
   * - ``cppcoreguidelines-pro-type-reinterpret-cast``
     - Byte storage views its bytes as objects (``reinterpret_cast`` plus ``std::launder``); casting through ``void*``
       instead stays forbidden (``bugprone-casting-through-void``).
   * - ``cppcoreguidelines-avoid-c-arrays``
     - ``std::unique_ptr<T[]>`` with ``make_unique_for_overwrite`` is the uninitialized buffer, which ``std::vector``
       would zero.
   * - ``cppcoreguidelines-pro-type-const-cast``
     - ``std::atomic_ref`` of a const object needs C++26; until then atomic loads of const blocks cast.
   * - ``bugprone-crtp-constructor-accessibility``
     - Private mixin constructors break inheriting constructors (``using Base::Base``) and aggregate initialization
       of derived types.
   * - ``misc-const-correctness``
     - In templates it reports variables as never modified that an overload chosen at instantiation does modify
       (``hash_combine``'s seed, fold-expression counters); following it made ``hash_combine`` recurse forever.
   * - ``google-explicit-constructor``
     - The standard library's own idioms need implicit conversions that it forbids, with no option to allow them:
       proxy references convert to their value (as ``std::vector<bool>::reference`` does, and iterator concepts
       require it), and views of mutable elements convert to views of const ones (as ``std::span`` does).
   * - ``portability-template-virtual-member-function``
     - It warns that other compilers (MSVC) instantiate unused virtual members of class templates; the libraries
       build only with GCC and Clang (Linux and macOS), which instantiate only what is used, so no build can check a
       fix.

Folders with their own ``.clang-tidy`` inherit the repository's and turn off more, each with its reason:

- **Tests**: literal values are the test data, fixed seeds keep runs reproducible, checks of moved-from objects use
  them after the move, validation tests cast invalid enum values, and values that throw in their moves test exception
  safety. Tests read optionals with ``value()``, whose ``bad_optional_access`` fails the test.
- **Benchmarks**: literal values are the benchmark sizes and data, and benchmarks register themselves during static
  initialization, which may throw.

Headers and templates also follow the :doc:`include_rules` and :doc:`template_rules` rules.

Functions
---------

The rules of this section have IDs (:doc:`reading_the_rules`); the examples are tyr's planning library, whose
collaborators are the successor generator, the state repository and the axiom evaluator.

- .. rule:: coding-free-functions
  .. rule:: C1

  :ruleid:`C1` :judgment:`judgment`
  **A library writes a function only for what urd cannot do; an operation is a member of the class it belongs to or a
  free function outside it, never both; a name says what the function returns or does, once for every type.**

  :Name: ``coding-free-functions``

  #. **Changing a record's form is urd's.** Packing, unpacking, viewing, interning a record as it is, hashing and
     comparing across forms: a library writes no function that only does one of these for one of its types (tyr's
     removed ``node(...)`` overloads, which unpacked a node from its index or its record, and
     ``intern_action_binding`` were such). A function whose body is one urd call does not exist.
  #. **A library's function computes what urd cannot**: the successors, the axiom closure, the check over all
     conditions, the initial node, an interning that does more than store (a state interned as its delta and its
     metric value).
  #. **A member or a free function.** A member where the operation belongs to the class itself; a free function where
     it lives outside the class: in another component, generic over several receiver types, or on a type the library
     does not own. Never both in C++: no free function only forwards to a member, nor a member to a free function.
     Python binds each free function also as a method of its receiver's class.

     - An operation on one object's data belongs to the service that does it: ``state_repository.find(state)``,
       ``state_repository.insert(transition)``, ``axiom_evaluator.extend(state)``,
       ``successor_generator.applicable(state)``, ``state_repository.initial_node(axiom_evaluator)``; one with no
       service is its data's (``successor.node()``).
     - An operation on a whole successor is the service's too, over one generic concept of the successors of every
       environment, so that the services know no environment: ``state_repository.find(successor)``,
       ``axiom_evaluator.extend(successor)``, ``successor_generator.applicable(successor)``,
       ``state_repository.insert(successor)`` (tyr's ``GeneratedSuccessor``; a deterministic successor has one state).
     - What varies by environment lives in the environment's directory: tyr's ``Environment<E, Kind>``, made from the
       successor generator, the state repository and the axiom evaluator (its constructor checks that the task fits),
       has the generation, ``successors(node, insert = true)``, ``for_each_successor(node, visit)`` and
       ``successor(node, transition)``, so that the services, which know no environment, declare none.
     - **A class that bundles services has only the operations that are its own** (the environment's, generation);
       it never forwards an operation of a service it holds (no ``environment.find(successor)``): a successor-wide step
       goes through the services' generic concept.
  #. **No forwarders.** A function that only passes a member through does not exist; a name that means the same in
     every kind is the exception (``num_variables``).
  #. **Names.** No ``get_`` (:rule:`S3.1`). A noun for what it returns (``successors``, ``successor``,
     ``initial_node``), a verb for what it does to its receiver (``find``, ``extend``, ``applicable``, ``insert``,
     ``require``). One name for every environment and kind, overloaded, with no suffix per type: what stores a
     record unless it is present is ``insert``, never ``register_<what>``, ``intern_<type>`` or ``insert_<type>``, as
     the type is its argument's.

  Whether a function only does what urd does, where an operation belongs and what a name says are what the code is
  meant to do; a reviewer checks them. A suffix per type is decided (:rule:`C1.1`).

- .. rule:: coding-no-type-suffix
  .. rule:: C1.1

  :ruleid:`C1.1` :decidable:`decidable`
  **No function is named** ``<stem>_<type>`` **beside another of its family.**

  :Name: ``coding-no-type-suffix``
  :Check: ``python -m pybrokkr.rules C1.1`` (with the compile database of a configured build)

  ``<type>`` is the snake_case of a class name a parameter's type writes (``ActionBinding``: ``action_binding``), or
  of that name without its last word where the word is a form (``Tag``, ``View``, ``Builder``, ``Data``:
  ``DeterministicTag`` is ``deterministic``); a template parameter of the function or of its class is no class name.
  Its family is a function of the same scope, declared in a header of the repository the header sees, named
  ``<stem>`` or ``<stem>_<other>`` with ``<other>`` a type of its own parameters. Both are findings:
  ``insert_action_binding(..., ActionBinding)`` beside ``insert``, ``find_node(..., NodeView)`` beside
  ``find_state(..., State)``. A name that ends in a type's name without a family is no finding (``set_cost(Cost)``,
  which names what it sets): the check reports a suffix only where the overloads it stands for are there.

  The check reads the declarations of each tracked header under ``include/`` as :rule:`S3.1` does: those at namespace
  scope outside an anonymous or a ``detail`` namespace, and the public members of public classes, each where it is
  first declared. Constructors have no name of their own.

- .. rule:: coding-argument-order
  .. rule:: C2

  :ruleid:`C2` :judgment:`judgment`
  **A function takes its receiver first, then the data it works on, then the other collaborators in the library's
  order, then its defaulted options, last an output parameter, then a callback.**

  :Name: ``coding-argument-order``

  #. **The receiver.** A free function's first argument is the object it would be a member of, its receiver
     (``this``): ``find(state_repository, successor)`` is ``state_repository.find(successor)``, so that moving a
     function between free and member never reorders the rest. The receiver is the service that owns the operation
     (C1), or the environment for generation; an operation with no service is one of its data's (``successor.node()``).
  #. **The data** it works on (a node, a transition, a successor), in the order of the phrase
     (``environment.successor(node, transition)``).
  #. **The other collaborators** in one order, the same in the whole library, without the receiver. tyr's: the
     successor generator, the state repository, the axiom evaluator, then the rest (heuristics, strategies, the
     execution context). A function that takes some of them keeps their relative order.
  #. **The defaulted options.**
  #. **Last an output parameter, then a callback.** A callback's own parameters follow the same order, its data
     first, as a callback has no receiver: ``for_each_successor`` calls ``visit(successor)``
     (C++ ``[&](SuccessorBuilder<DeterministicTag, Kind>& successor)``).
  #. **Template arguments**: what selects the variant first (``successors<DeterministicTag>``), the deduced ones after.
  #. **A function without a receiver or data, and a constructor**, order only their collaborators (3).

  Examples: ``environment.successors(node, insert = true)``, ``environment.for_each_successor(node, visit)``,
  ``environment.successor(node, transition)``, ``state_repository.find(successor)``,
  ``state_repository.insert(successor)``, ``state_repository.initial_node(axiom_evaluator)``, and the constructor
  ``Environment<E, Kind>(successor_generator, state_repository, axiom_evaluator)``. Python takes the same order under the same parameter names as C++.

  Which object is a function's receiver and which its data is what the function is meant to do; a reviewer checks
  it. The order of the collaborators (:rule:`C2.1`) and the place of outputs and callbacks (:rule:`C2.2`) are
  decided.

- .. rule:: coding-collaborator-order
  .. rule:: C2.1

  :ruleid:`C2.1` :decidable:`decidable`
  **The parameters whose type is a collaborator come in the library's order, but for a free function's receiver.**

  :Name: ``coding-collaborator-order``
  :Check: ``python -m pybrokkr.rules C2.1`` (with the compile database of a configured build)

  A repository lists its collaborators' class names, in order, in its ``pyproject.toml``; tyr's:

  .. code-block:: toml

     [tool.brokkr]
     collaborators = ["SuccessorGenerator", "StateRepository", "AxiomEvaluator", "Heuristic", "GoalStrategy",
                      "PruningStrategy", "ExecutionContext"]

  A parameter's type is a collaborator where, without its references, pointers and cv-qualifiers, as written or with
  its aliases resolved, and through one ``std::shared_ptr``, ``std::unique_ptr`` or ``std::reference_wrapper``, it is
  a listed class or a specialization of one (``const StateRepository<Kind>&``, ``ygg::ExecutionContextPtr``). Of a
  free function, the first parameter, where it is a collaborator, is its receiver and comes first whatever its place
  in the list; the others follow the list. A member's receiver is its object, so all its collaborators follow the
  list, as do a constructor's. The functions read are those of :rule:`C1.1`. A repository that lists none is not
  checked (``--collaborators a,b,...`` lists them for one run).

- .. rule:: coding-output-callback-last
  .. rule:: C2.2

  :ruleid:`C2.2` :decidable:`decidable`
  **Only outputs, callbacks and defaulted parameters follow an output parameter, and only callbacks and defaulted
  parameters follow a callback.**

  :Name: ``coding-output-callback-last``
  :Check: ``python -m pybrokkr.rules C2.2`` (with the compile database of a configured build)

  An output parameter is a non-const lvalue reference named ``out``, ``out_<what>`` or ``<what>_out``; a non-const
  reference named otherwise is a collaborator or the data a function changes. A callback is a parameter of type
  ``std::function``, ``std::move_only_function``, ``std::copyable_function`` or ``std::function_ref``, a pointer to a
  function, a template parameter (or ``auto``) constrained by ``std::invocable``, ``std::regular_invocable`` or
  ``std::predicate``, or a parameter named ``callback`` or ``<what>_callback``. A defaulted parameter may follow
  either, as C++ puts defaults last, and so may a parameter pack, which forwards. The functions read are those of
  :rule:`C1.1`, constructors left out.

nanobind
--------

The Python bindings (``python/src/``) are C++ and follow the core rules, with what nanobind requires:

- **Ownership.** ``python/src/.clang-tidy`` turns off ``cppcoreguidelines-owning-memory``: nanobind takes ownership
  of objects returned as ``new T`` with ``rv_policy::take_ownership``; types that cannot move are created that way.
- **The module file.** ``python/src/module.cpp`` holds nothing but nanobind's module macro and is excluded from
  clang-tidy (``CPP_CLANG_TIDY_FILTER_REGEX_EXCLUDE`` in ``peachycheck.yml``): the macro's global and its C variadic
  call are nanobind's.
- **Bindings only.** Binding code must not contain boilerplate: it contains class and function bindings and nothing
  else.
- **Handwritten files.** The package's root ``__init__.py`` and its stub, the root ``__init__.pyi``, are written by
  hand and must follow the same structure in every repository: the imports of the provider packages, the re-exported
  subpackages, ``__version__`` and the paths of the native build (``native_prefix()``, ``cmake_prefix()``,
  ``cmake_dir()``, ...). No other ``.pyi`` file may be written by hand.
- **Stubs.** Installing the package generates every other ``.pyi`` stub from the extension, and the package ships
  them with ``py.typed``. pyright checks the Python code against them, so reinstall after a change to the C++ code or
  the bindings; otherwise it reports the bindings as unresolved or untyped.
- **Import order.** A package's ``__init__.py`` imports the packages that provide its native libraries (such as
  ``pyyggdrasil``) before its own extension, so the imports that follow are not at the top of the file (``E402``).

Documentation
-------------

Documentation pages are reStructuredText, built by Sphinx with warnings as errors. peachycheck checks them with doc8
(lines of at most 120 characters) and codespell.
