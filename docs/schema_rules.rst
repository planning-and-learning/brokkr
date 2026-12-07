Schemas
=======

A schema fixes the exact form of a construct that recurs across the libraries, in every place it appears: its
definition, its view and its binding. Code either has that form or not, so a schema is decidable, and a new instance is
written by filling the schema in, not by copying a neighbor. They apply to every library of the chain and are
maintained only here.

Records
-------

A record is a type the libraries keep as flat byte buffers in a monotonically growing urd Store: a tag ``T``, its stored
form ``urd::data<T>``, its builder ``urd::builder<T, C>``, its views and their Python classes.

The examples use one library, ``lib``, with a component ``formalism`` and three records:

- ``Term``, an object or a variable;
- ``Predicate<F>``, a name and an arity, of a fact kind ``F`` (static or fluent);
- ``Atom<T, F>``, a predicate applied to terms, lifted (``T = LiftedTag``: its terms may be variables) or ground
  (``T = GroundTag``).

``<Name>`` is a record's name in CamelCase (``Atom``).

Kept flat, a record of any size costs no allocation of its own: a reused builder holds its fields, vectors included,
while it is built, and interning writes them into the Store's buffers, which only grow. Creating dynamically sized
objects therefore allocates nothing once those buffers have grown; an index handed out stays valid, as no record is
ever removed.

The record schema solves a problem that schema-driven data libraries such as `Protocol Buffers <https://protobuf.dev>`__
and `Cap'n Proto <https://capnproto.org>`__ also address: declare a structured type once, and get from that one
declaration how it is built, how it is read and how it reaches another language. Cap'n Proto comes closest. Its
generated code splits each struct into a Builder, which writes into arena segments, and a Reader, which reads the same
bytes in place, without a decoding step. urd's ``builder<T, C>`` and ``index_view<T, C>`` make the same split, and its
records are flat bytes as well. Protocol Buffers generates one message class that owns its fields and is encoded to and
decoded from a wire format.

The goal differs, and with it the design:

- **Deduplication instead of messages.** Both libraries build self-contained messages to exchange between programs: a
  message is a value, compared field by field, and neither keeps a store of distinct messages (Protocol Buffers'
  deterministic serialization is not canonical, so its bytes cannot serve as a key). A record lives in a Store that
  keeps each distinct record once and identifies it by a dense index: a builder interns its children first and brings
  its record into its domain's canonical form (sorted literals, say) before it is looked up, so that equal structures
  are one record; inserting an existing record returns its index, equality is comparing indices, and an index keys a
  table.
- **Typed references instead of embedded children.** A child of a message is embedded in it (Protocol Buffers copies
  submessages; a Cap'n Proto pointer stays within its message, and its builder cannot point twice at one object).
  Sharing a child would mean replacing it by an integer field, which the generated code neither types nor resolves. A
  child of a record is an ``index<T>`` of its own type, which its view resolves to the child's view, so records form one
  shared graph across the Store.
- **Reading through a context.** A Cap'n Proto Reader resolves pointers inside its own message. A view resolves its
  children through a context, the repository (S3), which can be layered over a frozen parent's (a Datalog program's
  rules refer to its planning task's atoms without copying them) or can nest the repositories its children live in.

.. raw:: html

   <figure class="record-diagram" style="margin: 1.5em 0; padding: 1em 1em 0.6em; text-align: center; border: 1px solid var(--color-background-border); border-radius: 0.4em;">
   <svg viewBox="0 0 1260 850" width="100%" style="max-width: 1260px; font-family: var(--font-stack--monospace); font-size: 13px;" role="img" aria-label="UML class diagram of a record, its Store, its index, its views, its builder, the Store of its builders and the borrowed view of a builder or a record">
     <defs>
       <marker id="uml-open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="10" markerHeight="10" orient="auto">
         <path d="M0,0 L11,6 L0,12" fill="none" stroke="currentColor" stroke-width="1.5"/>
       </marker>
     </defs>
     <g fill="none" stroke="currentColor" stroke-width="1.4">
       <rect x="460" y="20" width="340" height="130"/>
       <line x1="460" y1="70" x2="800" y2="70"/>
       <line x1="460" y1="100" x2="800" y2="100"/>
       <rect x="460" y="220" width="340" height="150"/>
       <line x1="460" y1="270" x2="800" y2="270"/>
       <line x1="460" y1="320" x2="800" y2="320"/>
       <rect x="460" y="430" width="340" height="190"/>
       <line x1="460" y1="480" x2="800" y2="480"/>
       <line x1="460" y1="550" x2="800" y2="550"/>
       <rect x="900" y="220" width="340" height="114" style="stroke: var(--color-brand-primary);" stroke-width="2.2"/>
       <line x1="900" y1="254" x2="1240" y2="254" style="stroke: var(--color-brand-primary);" stroke-width="2.2"/>
       <line x1="900" y1="304" x2="1240" y2="304" style="stroke: var(--color-brand-primary);" stroke-width="2.2"/>
       <rect x="900" y="460" width="340" height="94"/>
       <line x1="900" y1="494" x2="1240" y2="494"/>
       <line x1="900" y1="524" x2="1240" y2="524"/>
       <rect x="20" y="220" width="340" height="114"/>
       <line x1="20" y1="254" x2="360" y2="254"/>
       <line x1="20" y1="304" x2="360" y2="304"/>
       <rect x="20" y="430" width="340" height="190"/>
       <line x1="20" y1="480" x2="360" y2="480"/>
       <line x1="20" y1="550" x2="360" y2="550"/>
       <polyline points="190,220 190,85 446,85"/>
       <path d="M460,85 l-14,-9 l0,18 z" fill="var(--color-background-primary)"/>
       <polyline points="1070,220 1070,85 814,85"/>
       <path d="M800,85 l14,-9 l0,18 z" fill="var(--color-background-primary)"/>
       <line x1="360" y1="285" x2="458" y2="285" marker-end="url(#uml-open)"/>
       <line x1="900" y1="285" x2="802" y2="285" marker-end="url(#uml-open)"/>
       <path d="M630,370 l-7,10 l7,10 l7,-10 z" fill="currentColor"/>
       <line x1="630" y1="390" x2="630" y2="430"/>
       <line x1="190" y1="334" x2="190" y2="428" marker-end="url(#uml-open)"/>
       <line x1="1070" y1="334" x2="1070" y2="458" marker-end="url(#uml-open)"/>
       <line x1="800" y1="507" x2="898" y2="507" marker-end="url(#uml-open)"/>
       <line x1="360" y1="525" x2="458" y2="525" stroke-dasharray="6 4" marker-end="url(#uml-open)"/>
       <line x1="360" y1="320" x2="458" y2="446" marker-end="url(#uml-open)"/>
       <rect x="20" y="700" width="340" height="120"/>
       <line x1="20" y1="750" x2="360" y2="750"/>
       <line x1="20" y1="780" x2="360" y2="780"/>
       <path d="M190,700 l-7,-10 l7,-10 l7,10 z" fill="currentColor"/>
       <line x1="190" y1="680" x2="190" y2="620"/>
     </g>
     <g fill="currentColor" stroke="none">
       <text x="630" y="40" text-anchor="middle" font-style="italic" font-size="12">«mixin»</text>
       <text x="630" y="58" text-anchor="middle" font-weight="700">view_mixin&lt;Atom, V&gt;</text>
       <text x="470" y="120">+ predicate()</text>
       <text x="470" y="140">+ terms()</text>
       <text x="630" y="240" text-anchor="middle" font-style="italic" font-size="12">«pool»</text>
       <text x="630" y="258" text-anchor="middle" font-weight="700">Store</text>
       <text x="470" y="290" font-size="12">pool&lt;data&lt;Atom&gt;, index&lt;Atom&gt;&gt;</text>
       <text x="470" y="310" font-size="12">{flat, stable_refs, layered}</text>
       <text x="470" y="340">+ insert(data&lt;Atom&gt;) : index&lt;Atom&gt;</text>
       <text x="470" y="360">+ operator[](index&lt;Atom&gt;) : stored_ref&lt;Atom&gt;</text>
       <text x="630" y="450" text-anchor="middle" font-style="italic" font-size="12">«record»</text>
       <text x="630" y="468" text-anchor="middle" font-weight="700">data&lt;Atom&gt;</text>
       <text x="470" y="500">+ index : key&lt;Atom&gt;</text>
       <text x="470" y="520">+ predicate : index&lt;Predicate&gt;</text>
       <text x="470" y="540">+ terms : flat_vector&lt;index&lt;Term&gt;&gt;</text>
       <text x="470" y="570">+ fields()</text>
       <text x="470" y="590">+ cista_members()</text>
       <text x="1070" y="242" text-anchor="middle" font-weight="700" style="fill: var(--color-brand-primary);">index_view&lt;Atom, Store&gt;</text>
       <text x="910" y="274">- index : index&lt;Atom&gt;</text>
       <text x="910" y="294">- context : const Store*</text>
       <text x="910" y="324">+ member&lt;&amp;F&gt;()</text>
       <text x="1070" y="482" text-anchor="middle" font-weight="700">index&lt;Atom&gt;</text>
       <text x="910" y="514">+ value : uint32</text>
       <text x="190" y="242" text-anchor="middle" font-weight="700">borrowed_view&lt;Atom, Store, R&gt;</text>
       <text x="30" y="274">- record : const R*</text>
       <text x="30" y="294">- context : const Store*</text>
       <text x="30" y="324">+ member&lt;&amp;F&gt;()</text>
       <text x="190" y="450" text-anchor="middle" font-style="italic" font-size="12">«builder»</text>
       <text x="190" y="468" text-anchor="middle" font-weight="700">builder&lt;Atom, C&gt;</text>
       <text x="30" y="500">+ index : key&lt;Atom&gt;</text>
       <text x="30" y="520" font-size="12">+ predicate : child&lt;Predicate, C&gt;</text>
       <text x="30" y="540" font-size="12">+ terms : vector&lt;child&lt;Term, C&gt;&gt;</text>
       <text x="30" y="570">+ fields()</text>
       <text x="409" y="277" text-anchor="middle" font-size="12">context</text>
       <text x="851" y="277" text-anchor="middle" font-size="12">context</text>
       <text x="640" y="412" font-size="12">0..*</text>
       <text x="198" y="385" font-size="12">record (R = builder)</text>
       <text x="372" y="368" font-size="12">record</text>
       <text x="372" y="383" font-size="12">(R = data)</text>
       <text x="1078" y="400" font-size="12">index</text>
       <text x="849" y="499" text-anchor="middle" font-size="12">index</text>
       <text x="409" y="517" text-anchor="middle" font-size="11">«same fields»</text>
       <text x="190" y="720" text-anchor="middle" font-style="italic" font-size="12">«slots»</text>
       <text x="190" y="738" text-anchor="middle" font-weight="700">Store</text>
       <text x="30" y="770" font-size="12">slots&lt;builder&lt;Atom, C&gt;&gt;</text>
       <text x="30" y="800" font-size="12">+ make_handle() : handle&lt;builder&lt;Atom, C&gt;&gt;</text>
       <text x="198" y="640" font-size="12">0..*</text>
     </g>
   </svg>
   <figcaption>The record <code>Atom</code> in UML. The Store keeps each record once and hands out its index; a view
   holds an index and the Store (its context) and inherits the field getters of its mixin. The builder has the record's
   fields, each as its counterpart (S2), and only mutates; builders are pooled in a Store of slots, so building allocates
   nothing once the slots have grown. A borrowed view reads a builder, or a record not in the Store, with the same
   mixin.</figcaption>
   </figure>

A repository reads a record by its index (``operator[]``, unchecked, and ``at``, checked), and inserts and finds a
record from its builder or its ``urd::data<T>``. A builder is found by its identity (its identifying fields and the
fields its key reads, nothing stored) and inserted; where its record is stored already, either gives the builder the
stored record's other fields and its key (a state's derived atoms), and a new record's builder its key.

.. note::

   **Keys of several parts.** A record numbered within another (a row within its relation) is identified by a key of
   several parts, ``urd::key<Ts...>``, resolved in order, each part selecting the container the next is looked up in:
   ``urd::key<F, Row<F>>`` is a row's relation, then the row there. A specialization ``urd::key_of<T>`` beside the tag
   names it (``urd::key_t<T>``; ``urd::key<T>`` by default). ``urd::index<T>`` is the key of one part, so every lookup,
   insertion and count takes a key, whatever its number of parts. The record holds its own part as ``index`` and the
   parts before it as fields (a row's ``relation``); its ``key()`` joins them (S1).

.. note::

   **A compressed record.** A lookup hands a record out as ``urd::stored_ref<T>``, by value: by default a reference to
   the stored ``urd::data<T>``, each field read in place, under a numbered key. A kind its Store keeps in a form of its
   own declares so by one specialization ``urd::compressed_form<T>`` beside the tag: ``using ref = R;``, what a lookup
   hands out; ``template<auto Member> static auto read(const R&);``, each field of ``data<T>`` read from it; and, only
   where the Store names a record by a handle rather than a number, ``using key_value = H;`` and ``static constexpr H
   none;``, the handle that names nothing (its key is ``urd::key<T>`` as any other's; ``urd::index<T>`` names a number
   and does not exist for it). ``urd::data<T>`` stays the owning form a record is inserted and found from. A row is
   stored packed at its columns' widths: its ``ref`` is ``PackedRow<F>``, a reader of its bits and of its slot's
   relation. A state's storage is stored in its pool's tree, its ``ref`` a reader of the pool and its key, its values
   unpacked on reading, named by the pool's handle. The views read every form through the same mixin (S3). This is the
   one customization point of how a record is stored.

- .. rule:: schema-record-data
  .. rule:: S1

  :ruleid:`S1` :decidable:`decidable`
  **A record is** ``urd::data<T>``, **with an index, its fields and nothing else.**

  :Name: ``schema-record-data``
  :Check: ``python -m pybrokkr.rules S1`` (with the compile database of a configured build)

  The tag ``T`` is an empty struct (``struct Term {};``), or a template of tags (``template<FactKind F> struct
  Predicate {};``). Each tag has one specialization ``data<T>``; a family of tags has one partial specialization per
  shape of its members whose fields differ (the lifted and the ground atoms), or one for the whole family.

  Each specialization has, in this order:

  #. ``urd::key<T> index;``, where the record has an index: its own part of its key (a number, or a handle its Store
     hands out), which its Store writes at insertion, empty until then. A value held in other records has none
     (Values);
  #. the fields, data members of any type that urd can store as bytes;
  #. ``data() = default;`` and the constructor from the fields in order, which leaves ``index`` empty;
  #. either the copy deleted and the move and the destructor defaulted, as in the example, so that a copy that would
     cost the record's size is a compile error; or, for a trivially copyable record (indices and numbers only), its
     declaration that it is copied, which the compiler checks:

     .. code-block:: cpp

        static constexpr bool copyable() noexcept
        {
            static_assert(std::is_trivially_copyable_v<data>, "a copyable record is trivially copyable");
            return true;
        }

  #. ``fields()``, which names each field once, under its member's name: ``urd::Fields<urd::field<"<member>",
     &data::<member>>...>``. A field also says what the record promises of it, by the tags a Store promises them: a
     list the record holds as a set is ``urd::field<"<member>", &data::<member>, urd::sorted, urd::unique>``, and the
     library canonicalizes it so before it interns the record, with no list of such members elsewhere. A field its
     ``key()`` reads that does not identify the record is ``urd::field<"<member>", &data::<member>, urd::key_part>``,
     which a lookup by identity writes beside the identifying fields, so that the key's parts select the container the
     record is looked up in (a row's ``relation``, whose values alone identify it); urd checks that the identifying
     fields and the key parts hold every part of the key but the last (``urd::LookedUpByFields``);
  #. ``identifying_members()``, only where the record stores more than identifies it: the members that make it what it
     is (``urd::Members<&data::<member>...>``, or its index where a registered record is its index). A record that
     declares none is identified by all its fields;
  #. ``cista_members()``: ``urd::cista_members_of<data>()``, the index and the fields in their order;
  #. ``key()``, where it has an index: its whole key, ``urd::key_t<T>``, the one way urd reads it: the fields that
     select the container it lies in, if any, then its index (an atom's ``urd::key<Atom>(index)``, a row's
     ``urd::key<F, Row<F>>(relation, index)``).

  A record declares nothing else: no other function, alias, variable or ``static_assert``. A value derived from the
  fields is a function of the view (S3), not a member. The lifted atoms' record:

  .. code-block:: cpp

     // include/lib/formalism/atom_data.hpp
     namespace urd
     {
     template<lib::formalism::FactKind F>
     struct data<lib::formalism::Atom<lib::LiftedTag, F>>
     {
         urd::key<lib::formalism::Atom<lib::LiftedTag, F>> index;
         urd::index<lib::formalism::Predicate<F>> predicate;
         urd::flat_vector<urd::index<lib::formalism::Term>> terms;

         data() = default;
         data(urd::index<lib::formalism::Predicate<F>> predicate_, urd::flat_vector<urd::index<lib::formalism::Term>> terms_) :
             index(), predicate(predicate_), terms(std::move(terms_)) {}
         data(const data& other) = delete;
         data& operator=(const data& other) = delete;
         data(data&& other) = default;
         data& operator=(data&& other) = default;
         ~data() = default;

         static constexpr auto fields() noexcept
         {
             return urd::Fields<urd::field<"predicate", &data::predicate>, urd::field<"terms", &data::terms>> {};
         }
         static constexpr auto cista_members() noexcept { return urd::cista_members_of<data>(); }

         urd::key<lib::formalism::Atom<lib::LiftedTag, F>> key() const noexcept
         {
             return urd::key<lib::formalism::Atom<lib::LiftedTag, F>>(index);
         }
     };
     }

- .. rule:: schema-record-builder
  .. rule:: S2

  :ruleid:`S2` :decidable:`decidable`
  **A record's builder is** ``urd::builder<T, C>``, **with the record's index and fields, each as its counterpart, and
  functions that change it; a builder-only kind has a builder and no record.**

  :Name: ``schema-record-builder``
  :Check: ``python -m pybrokkr.rules S2`` (with the compile database of a configured build)

  A record that is built before it is interned has a builder: a specialization ``urd::builder<T, C>`` with the template
  header of its record and the type ``C`` of the context it is read through (a type only: no member holds a context).
  Each specialization has, in this order:

  #. ``urd::key<T> index;``, where its record has one;
  #. for each field of ``data<T>``, in its order and under its name, its counterpart, written out: a key
     ``urd::index<U>`` (a key of several parts: its last part ``U``) becomes ``urd::child<U, Context>`` (the key, or a
     handle that owns a builder or a record not interned yet), an ``urd::index_variant<L>``
     ``urd::child_variant<L, Context>``, a value held in place (``urd::data<U>`` of a kind whose record has no index
     and that has a builder) ``urd::builder<U, Context>`` (a plain value, with no builder, stays as it is), a key of a
     label (a kind for which ``urd::resolution<urd::index<U>>`` is specialized: it names no stored record) or of a kind
     with no record (no ``urd::data<U>``, as a key part numbering what is not stored) itself, urd's flat containers std's (a ``flat_vector`` a ``std::vector``, a
     ``flat_optional`` a ``std::optional``) of counterparts, a flat Store (``urd::Store<urd::sequence<E>, urd::flat>``) a
     Store of counterparts (``urd::Store<urd::sequence<E'>>``, with whatever tags the builder needs, or a ``set`` or
     ``multiset`` Store of them for a sorted list), anything else stays as it is, or is a type the record's
     field is assigned from (``operator=(const X&)``, as a state's bits are from their dense set). ``Context`` is the repository that holds ``U``'s records (``C`` for the
     record's own); the library's aliases are read through, an alias inside the builder is not (below). A field whose
     record type a trait or a template parameter's member computes (``typename choice_of<T, E>::type``,
     ``typename F::template Operand<T>``) is not compared by the check: which type it is depends on the trait's
     specializations or the parameter, and the compiler rejects a builder field that does not take it where
     the builder is assigned (``urd::assign``);
  #. where it keeps something for its repository that is no field of its record (a successor state's parent and its
     changes from it, by which the repository stores it as a difference), those fields of its own, after its record's:
     ``fields()`` does not name them, so they are neither interned nor bound;
  #. ``fields()``, as its record's, by member pointers of the builder, and ``identifying_members()`` where its record
     declares it;
  #. public member functions that change it, none ``const`` and none ``static``: a builder is read through its view
     (S3), so a public read on it would be a second place for it;
  #. ``functions()``, where it has public member functions, each listed under its Python name
     (``urd::function<"clear", &builder::clear>``), so that what a builder offers in Python is decided where it is
     (S4).

  A builder declares nothing else: no base, constructor, alias, variable, friend, nor a member that refers to its
  context. Its fields have no default member initializer but ``{}``: each starts at its type's default (a child holds
  its key, the none key, a builder held in place is default-made, a value is value-initialized: a scalar is given
  ``{}``, so no field is left indeterminate), and anything else is written
  by whoever checks the builder out. A builder whose child owns a record is move-only; ``urd::clone`` copies it deeply.
  A child's handle is never null: a child holds its key until it is given a builder, drawn from a repository's pool
  (``urd::builder_of(child, pool)``, or ``builder_of(child, make)``), or a record of its own; a builder is not moved
  out of its handle. The lifted atoms' builder:

  .. code-block:: cpp

     // include/lib/formalism/atom_builder.hpp
     namespace urd
     {
     template<lib::formalism::FactKind F, typename C>
     struct builder<lib::formalism::Atom<lib::LiftedTag, F>, C>
     {
         urd::key<lib::formalism::Atom<lib::LiftedTag, F>> index;
         urd::child<lib::formalism::Predicate<F>, C> predicate;
         std::vector<urd::child<lib::formalism::Term, C>> terms;

         static constexpr auto fields() noexcept
         {
             return urd::Fields<urd::field<"predicate", &builder::predicate>, urd::field<"terms", &builder::terms>> {};
         }

         void clear() noexcept { terms.clear(); }

         static constexpr auto functions() noexcept { return urd::Functions<urd::function<"clear", &builder::clear>> {}; }
     };
     }

  .. note::

     **A builder-only kind.** A kind whose tag declares ``using storage = urd::builder_only;`` (a plan, a successor) is
     never interned: it has a builder and no ``urd::data<T>``, and no index. Its builder holds children
     (``urd::child<U, C>``) and std containers of them, never a key or a flat container, and is otherwise as above.

  .. note::

     **Values that are children by their position.** A list field whose elements are children or plain values by
     their position (a row's values: an object where its relation's column is one, a number otherwise) says which by
     a specialization ``urd::element_children<&data<T>::<field>>`` beside the record: ``is_child(record, context,
     position)``, and ``child`` and ``element``, which convert one to the other. urd builds, copies and interns such a
     field element by element, a child as any other child: a row copied into another repository has its objects copied
     with it.

- .. rule:: schema-record-view
  .. rule:: S3

  :ruleid:`S3` :decidable:`decidable` **A record's view has one** ``<field>()`` **per field and may derive more from
  them, never reading** ``record()``.

  :Name: ``schema-record-view``
  :Check: ``python -m pybrokkr.rules S3`` (with the compile database of a configured build)

  A record's views (``urd::index_view``, and the borrowed, owning and shared views of its ``data<T>`` or
  ``builder<T, C>``) take their accessors from the specialization ``urd::view_mixin<T, V>`` of its tag. Each mixin has,
  in this order:

  #. a private ``self()``, the view: ``static_cast<const V&>(*this)``;
  #. for each field of ``fields()``, in order, ``<field>()``, which returns
     ``self().template member<&urd::record_of<V>::<field>>()``: the field resolved through the view's context;
  #. any further member derived from the fields (whether it is ground, a filtered range), built on the getters above;
  #. ``functions()``, which lists every member beyond ``self()`` and the field getters, and the free functions offered
     with the view, each under its Python name with an ``urd::arg`` per further parameter
     (``urd::function<"value", &view_mixin::value, urd::arg<"column">>``). A member template whose template arguments
     its callers write (``get<FluentTag>()``) is C++'s alone and not listed.

  A mixin declares member functions only (no data member, alias, nested type or using-declaration), has no base but its
  tag's mixin (a held form's mixin may inherit it), and never calls ``record()``, which would bypass the resolution
  ``member<>`` does and tie the view to how the record is laid out. A function derives something new: none only
  forwards a path of getters its callers could read themselves (``name()`` as ``symbol().name()``).

  A family of tags has a mixin per record specialization, or one generic mixin over its own parameters that serves
  several (``view_mixin<Atom<T, F>, V>`` serves the lifted and the ground atoms). The lifted atoms' mixin, with a
  derived function:

  .. code-block:: cpp

     // include/lib/formalism/atom_view.hpp
     namespace urd
     {
     template<lib::formalism::FactKind F, typename V>
     struct view_mixin<lib::formalism::Atom<lib::LiftedTag, F>, V>
     {
     private:
         const V& self() const noexcept { return static_cast<const V&>(*this); }

     public:
         auto predicate() const noexcept { return self().template member<&urd::record_of<V>::predicate>(); }
         auto terms() const noexcept { return self().template member<&urd::record_of<V>::terms>(); }

         // Derived: whether none of its terms is a variable.
         bool is_ground() const noexcept
         {
             return std::ranges::none_of(terms(), [](auto term) { return term.is_variable(); });
         }

         static constexpr auto functions() noexcept { return urd::Functions<urd::function<"is_ground", &view_mixin::is_ground>> {}; }
     };
     }

  ``is_ground`` may as well be a free function over the view, declared before the mixin and listed the same way
  (``&lib::formalism::is_ground<V>``); Python calls it as the same method, ``atom.is_ground()``.

  .. note::

     **A key of the library's own.** A field whose type no context resolves as an ``urd::index`` (a label, a packed
     handle) tells urd how a view reads it by a specialization ``urd::resolution<M>`` beside the type: ``of``, the
     field as its getter returns it, and ``stored``, the field written from what reads as it. A label that names
     nothing reads as itself.

- .. rule:: schema-public-names
  .. rule:: S3.1

  :ruleid:`S3.1` :decidable:`decidable`
  **A public name has no** ``get_`` **prefix.**

  :Name: ``schema-public-names``
  :Check: ``python -m pybrokkr.rules S3.1`` (with the compile database of a configured build)

  What a view's getter is (S3), every public name is: a free function, a member function or a data member of any
  class, in C++ and in Python, is named for what it returns or does (``size()``, ``repository()``), never
  ``get_size()``. A member template its callers name with template arguments is ``get<T>()``, with no suffix.

  The check reads the declarations of each tracked header under ``include/``: those at namespace scope outside an
  anonymous or a ``detail`` namespace, and the public members of public classes. A name the repository only uses
  (``std::get_if``) or another library declares is not the repository's own, and is no finding. The Python names
  (the bindings' and a package's own) are reviewed by hand.

- .. rule:: schema-call-shape
  .. rule:: S3.2

  :ruleid:`S3.2` :judgment:`judgment`
  **What stores a record unless it is present is named** ``insert``, **and a function's parameters come in one order:
  both as** :rule:`C1` **and** :rule:`C2` **state them.**

  :Name: ``schema-call-shape``

  The names of functions and the order of their parameters hold for every function, not only a record's, and are
  maintained with the coding rules: :rule:`C1` (``insert``, no ``register_<what>``, ``intern_<type>`` or
  ``insert_<type>``) and :rule:`C2` (the receiver first, then the data, the other collaborators, the defaulted options,
  an output, a callback), with the checks :rule:`C1.1`, :rule:`C2.1` and :rule:`C2.2`.

- .. rule:: schema-record-binding
  .. rule:: S4

  :ruleid:`S4` :decidable:`decidable`
  **A record is bound in Python by** ``urd::python::bind_index<T>(m)`` **where it holds its index,**
  ``urd::python::bind_data<T>(m)``, ``urd::python::bind_builder<T, C>(m)`` **for its builder and its builder's view,
  and** ``urd::python::bind_view<View>(m)`` **for each of its other views, one class each, and by nothing else.**

  :Name: ``schema-record-binding``
  :Check: ``python -m pybrokkr.rules S4`` (with the compile database of a configured build)

  urd binds a record's fields, its index, comparison, hashing, ``str`` and ``repr``, and its views' field getters and
  ``functions()`` (S3). The classes are named from ``urd::name<T>()``, the tag's ``static constexpr std::string_view
  name``, so that no binding names a record or a field by hand:

  .. list-table::
     :header-rows: 1
     :widths: 22 78

     * - Class
       - Members
     * - ``<Name>Index``
       - ``bind_index``, ``urd::index<T>``: ``value``, ``is_none()``, ``int()``, comparison and hashing; bound once,
         before ``bind_data``, by whichever module binds it first
     * - ``<Name>Data``
       - ``bind_data``, ``urd::data<T>``: an ``__init__`` from the fields in order, each field read and written under
         its name, comparison by the identifying members, ``str`` and ``repr``
     * - ``<Name>``
       - ``bind_view``, the view: each ``<field>()``, comparison and hashing by its identity, ``str`` and
         ``repr``, ``context()``, ``index()``, and the entries of ``functions()``. ``<Name>`` reads a stored record
         (``urd::index_view``), ``<Name>DataView`` a ``urd::data<T>`` held elsewhere (a field of another record),
         ``<Name>BuilderView`` a builder; one that owns or shares what it reads has ``Owned`` or ``Shared`` before
         these (``OwnedAtomBuilderView``)
     * - ``<Name>Builder``
       - ``bind_builder``, ``urd::builder<T, C>``: an ``__init__`` that takes each field by its name, every one
         optional, ``set_<field>(value)`` for each field, the entries of its ``functions()`` (S2), and
         ``view(context)``, its ``<Name>BuilderView``, bound with it. A repository interns a builder with its children
         (``Repository.insert(builder)``)

  What a view offers in Python is decided where the view is, by ``fields()`` and ``functions()``, never by a ``.def``
  in a binding. A function that takes more than the view (options, a context) is an algorithm over it, bound with
  ``m.def``.

  .. code-block:: cpp

     // python/src/pylib/formalism/atom.cpp
     urd::python::bind_index<lib::formalism::Atom>(m);
     urd::python::bind_data<lib::formalism::Atom>(m);
     urd::python::bind_builder<lib::formalism::Atom, lib::Repository>(m);  // set_predicate, set_terms, clear, view; AtomBuilderView
     urd::python::bind_view<lib::formalism::AtomView>(m);  // predicate, terms and functions(): is_ground

  .. note::

     **Serialization.** A record is serialized (``pyyggdrasil.serialization``) by all its ``fields()``, in order, under
     their names, through a view of any form (index, borrowed, owning, shared) or held as it is: no record leaves a
     field out, the caller selects per table (``register_table(type, name, prefix, fields=..., project=...)``). A type
     that is no record declares ``describe_fields`` beside it (a search's plan, a task), or ``serialize_as`` where it is
     written as another (a packed state as its unpacked state). Each module directory of the bindings binds the
     serialization hooks of the types it binds, in one call ``ygg::python::bind_serialization(types)`` at the end of its
     ``bind_module_definitions``, and the conversions of the repository it binds (``URD_PYTHON_CONVERSIONS``) in its
     ``conversions.hpp`` and ``conversions.cpp``: no ``serialization`` or ``conversions`` directory, and nothing at the
     package's root but its module.

     .. code-block:: cpp

        // python/src/pylib/formalism/serialization.cpp
        void bind_serialization()
        {
            ygg::python::bind_serialization(boost::mp11::mp_append<ygg::python::index_views<Repository, RepositoryTypes>,
                                                                   boost::mp11::mp_list<Plan, Task>> {});
        }

  .. note::

     **Names of a family.** A tag of a family is named after its arguments where the records of one module need names
     of their own (``urd::joined_name<"Atom", Tag::name>``), and not where each is bound in a module of its own.

Values
------

A value is a record no Store holds: ``urd::data<T>`` with no index, compared, hashed, written and bound as a record is,
by S1 to S4. A value that holds a child (an index of a record) is built by its builder and read through its views, as a
record. A value with neither an index nor a child (two numbers, a label: ``urd::PlainValue``) is held, built and read as
it is, with no builder or view of its own.

A value is written in place, field by field: into a builder, into a record and from a record read in its stored form,
a flat vector by ``set`` (its buffer kept), so that a value holding buffers (a plan's columns) is never copied whole;
not being trivially copyable, it deletes its copy (S1), and Python reads its fields in place and writes clones
(``urd::clone``).

- .. rule:: schema-value
  .. rule:: S5

  :ruleid:`S5` :decidable:`decidable`
  **A value, a type that declares** ``fields()`` **and** ``identifying_members()`` **and is no record, is a plain
  struct.**

  :Name: ``schema-value``
  :Check: ``python -m pybrokkr.rules S5`` (with the compile database of a configured build)

  A record is stored (S1 to S4); what is not stored is a value, written as a plain struct, never a ``urd::data<T>``:
  its data members public, each named by ``fields()``, in order, and ``identifying_members()`` saying which compare
  it. A record's field may be a value, and a key of the library's own (one ``urd::resolution`` reads) is one. A type
  with ``fields()`` alone is printable, not a value. A class with behaviour (private state, member functions) declares
  no ``fields()`` and is written by a ``fmt::formatter`` of its own. A plain value, the bounds of an interval:

  .. code-block:: cpp

     // include/lib/formalism/bounds.hpp
     namespace lib::formalism
     {
     struct Bounds
     {
         std::int64_t lower;
         std::int64_t upper;

         static constexpr std::string_view name = "Bounds";

         static constexpr auto fields() noexcept { return urd::Fields<urd::field<"lower", &Bounds::lower>, urd::field<"upper", &Bounds::upper>> {}; }
         static constexpr auto identifying_members() noexcept { return urd::members_of(fields()); }
     };
     }

Status
------

``python -m pybrokkr.rules S`` checks S1 to S5 on every tracked file, tests included, and S3.1 on the headers under
``include/``; what it reports is where a library does not follow them yet. A file it cannot parse is a finding, not a
skip.
