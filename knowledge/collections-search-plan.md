# Collections and Search

Collections opens the institution grid. Home introduces the project and links to the Wienbibliothek cube in the full OPEN workspace. Explore combines search, filters and object details in the local workspace. A researcher can search the current selection or the full release by name, subject, phrase or identifier. Map and Space-time cube open their contributing objects in Explore. [Workspace design](../site/DESIGN.md#collection-workspace).

## 1. Selection and collection profiles

Use a collection checkbox with empty, mixed and full states. Choosing a type in an empty card includes those objects. Removing the last type removes the collection. Count overlapping types by unique object ID. Filter the catalogue by institution name while preserving its order and selection. Keep the institution link, type glyphs, count and field coverage inside the card. Show the collection scope and current selection where a reader acts on them.

Compare a large mixed collection, a small collection of unclassified objects and a smaller mixed collection. Check that the most frequent type, rare types and counts can be read without opening anything. Use whitespace, aligned tabular numerals, restrained typography and a consistent type palette. Reserve a separate accent for interaction. Keep keyboard focus, readable contrast and visible accessible names. Remove decorative rules and eyebrow copy.

## 2. Explore collections together

Allow opening the union of selected objects even when the collections share no connection. Keep an explicit connection workflow for a common type, place, person or period. Preserve role, source and status controls. Put the criterion before the comparison action and distinguish unique objects from counts of connections. Test full, subset, disjoint and overlapping selections.

## 3. Search across the release

Build a static, versioned search index during export. Search identifier, title, supplied people, subjects and description. Rank identifiers and exact names or phrases first. Support attested name variants while showing the original matching field. Offer keyboard-operable suggestions, collection/type/date refinement, original text snippets and collection attribution. Distinguish an empty result from an unavailable index. Evaluate lexical retrieval before introducing model-generated similarity.

## 4. Integrate and verify

Pass the same filtered objects to Explorer, Map and Space-time cube. Preserve the query and filters on return and show how many results can be plotted under each view's rules. Keep undated and unlocated objects discoverable. Verify navigation, keyboard selection, reload and browser Back. Check exact ID lookup, ambiguous names, alias matches, mentions in descriptions, missing fields, no matches and fetch failure. Use Karl der Große, Carl der Grosse and Carolus Magnus as a real retrieval exercise. A mention alone establishes no depicted-person role.

## Evidence and release

Run regression suites and desktop browser tasks. Identify the tested release, compare cold network transfer and latency on representative and full OPEN data, and inspect the rendered interface. Review failures against the original fields. Record measurements, scope and remaining limitations. Static search assets must correspond to the same release as the displayed catalogue.
