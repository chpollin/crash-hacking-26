"""Restore the early collection list and route missing places through Explore."""

from pathlib import Path


def install(out: Path) -> None:
    early = (out / "early/shared/filterbar.js").read_text(encoding="utf-8")
    filters = out / "shared/filterbar.js"
    bar = filters.read_text(encoding="utf-8")
    providers = early[
        early.index("  const providers =") : early.index("  const metaRoles =")
    ]
    providers = providers.replace("const q = fold(", "const q = searchKeys(").replace(
        "!!q && !fold(meta.providers[slug].name ?? slug).includes(q)",
        "rank(searchKeys(meta.providers[slug].name ?? slug), q) === 3",
    )
    bar = (
        bar[: bar.index("  const providers =")]
        + providers
        + '  const selectedCollections = h("span", { class: "collection-selected", hidden: true });\n'
        + bar[bar.index("  const hasObjectTypes =") :]
    )
    bar = bar.replace("const COLLECTION_HITS = 6;\n", "")
    bar = bar.replace("collectionSearch.element, false", "[provSearch, provList], true")
    bar = (
        bar[: bar.index("  const collectionGroup =")]
        + bar[bar.index("  typeGroup?.addEventListener") :]
    )
    bar = (
        bar[: bar.index("      counts = v.providerCounts;")]
        + """      for (const [slug, o] of provOpts) {
        o.set(!!state.providers?.has(slug), v.providerCounts[slug] ?? 0, !!v.providerApprox[slug]);
        o.label.hidden = provHidden(slug);
      }
"""
        + bar[bar.index("      updateObjectTypes(v.objectTypes);") :]
    )
    bar = bar.replace(
        "searchOverlay.hidden = true;", "searchOverlay.hidden = !wide.matches;"
    )
    bar = bar.replace(
        "  function closePlaceSearch(",
        """  const wide = matchMedia("(min-width: 62rem)");
  wide.addEventListener("change", () => closePlaceSearch());
  closePlaceSearch();

  function closePlaceSearch(""",
    )
    bar = bar.replace(
        "if (focus) searchToggle.focus",
        "if (focus && !wide.matches) searchToggle.focus",
    )
    filters.write_text(bar, encoding="utf-8")

    app = out / "shared/app.js"
    js = app.read_text(encoding="utf-8")
    js = js.replace(
        "onclick: () => setView(v.id, {}, true)",
        "onclick: () => setView(v.id, v.id === PART_VIEW && missingScope() ? { ...collectionOverview(), teil: null } : {}, true)",
    )
    js = js.replace(
        "  switchEl.replaceChildren(...viewButtons);",
        """
  const missingScope = () => state.view === PART_VIEW && ["datum", "weder", "unplaced"].includes(state.teil);
  const number = h("span", { class: "unplaced-count" });
  const missing = h("button", {
    type: "button", "data-view": "unplaced", "aria-pressed": "false",
    onclick: () => setView(PART_VIEW, { ...collectionOverview(), teil: "unplaced" }, true),
  }, "Without place", number);
  const explore = viewButtons.find(button => button.dataset.view === PART_VIEW);
  switchEl.replaceChildren(...viewButtons, missing);""",
    )
    js = js.replace(
        "    showCount(v);",
        """    showCount(v);
    const active = missingScope();
    // The cube's optional lower axis bound does not apply to Explore.
    const allYears = state.from === null && state.to === null;
    const total = allYears ? v.band.unplaced.reduce((sum, n) => sum + n, v.band.unplacedUndated)
      : countInPart(v.composition, "unplaced");
    number.textContent = num(total);
    missing.setAttribute("aria-label", "Without place, " + nRecords(total));
    missing.setAttribute("aria-pressed", String(active));
    explore.setAttribute("aria-pressed", String(state.view === PART_VIEW && !active));
    stageWrap.setAttribute("aria-label", active ? "Without place" : viewById(state.view).label);""",
    )
    app.write_text(js, encoding="utf-8")
    with (out / "experiment.css").open("a", encoding="utf-8") as css:
        css.write("\n" + Path(__file__).with_suffix(".css").read_text(encoding="utf-8"))
