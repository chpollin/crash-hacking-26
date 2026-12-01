import { dateRoles, personRoles, placeRoles, unclassifiedType } from "./labels.js";
import { h, icon, num } from "../shared/dom.js";
import { institutionWebsites } from "./institution-websites.js";
import { candidateSelection, collectionPart, evaluateSelection, fieldProfile } from "./selection.js";
import { checkbox, countOf, keyedButton, restoreFocus, selectControl } from "./collection-controls.js";
import { createCollectionEvidence } from "./collection-evidence.js";
import { collectionPictogram, objectShare, pictogramUnit, typeFigure } from "./collection-type-figure.js";
import { candidatePreview, participantCounts, summarizeProfile } from "./collection-candidates.js";

const CONNECTIONS = [
  ["type", "Same object type"],
  ["place", "Shared place"],
  ["person", "Shared person"],
  ["period", "Both represented in the selected period"],
];
const PLACE_ROLES = ["depicted", "creation", "current", "publication"].map(id => [id, placeRoles[id]]);
const selectedCount = (draft) => Object.keys(draft.collections).length;
const own = (obj, key) => Object.hasOwn(obj, key);
const PAGE_SIZE = 12;

export function renderCollections({ container, catalog, work, previousView, index,
  loadIndex, loadCandidates, lookup, loadDetail, commit, cancel, signal }) {
  const baseline = structuredClone(work);
  let draft = structuredClone(work);
  let exact = index;
  let exactResult;
  let error;
  let revision = 0;
  let previews = new Map();
  const summaries = new Map();
  const candidateTypes = new Map();
  const subsetProfiles = new Map();
  const subsetErrors = new Map();
  const shownSharedKeys = new Map();
  let showShared = false;
  const body = h("div", { class: "collection-page" });
  const rows = [...catalog.collections].sort((a, b) => a.name.localeCompare(b.name, "en"));
  const rowsById = new Map(rows.map(row => [row.id, row]));
  const names = new Map(rows.map(row => [row.id, row.name]));
  const registeredTypes = [...catalog.types.filter(type => type.id !== unclassifiedType.id), unclassifiedType];
  const labels = new Map(registeredTypes.map(type => [type.id, type.label]));
  const typesByRow = new Map(rows.map(row =>
    [row.id, registeredTypes.filter(type => row.typeCounts[type.id] > 0)]));
  const unit = pictogramUnit(rows);
  const pictograms = new Map(rows.filter(row => row.count >= unit).map(row =>
    [row.id, new Map(typesByRow.get(row.id).map(type =>
      [type.id, collectionPictogram(type, row.typeCounts[type.id], unit)]))]));
  const hasWork = () => selectedCount(draft) > 0;
  const isDirty = () => JSON.stringify(draft) !== JSON.stringify(baseline);
  const stale = current => signal?.aborted || current !== revision;
  const evidence = createCollectionEvidence({ root: body, catalog, names, labels, loadIndex, lookup, loadDetail, typesFor });
  container.replaceChildren(body);

  function change(update, { keepKeys = false } = {}) {
    update();
    if (!keepKeys) {
      draft.keys = null;
      shownSharedKeys.clear();
      evidence.clear();
    }
    refresh();
  }

  function resultForAll() {
    if (!exact) return null;
    exactResult ??= evaluateSelection(exact, { ...draft, scope: "full", keys: null });
    return exactResult;
  }

  function getSummary(id) {
    if (!summaries.has(id)) {
      summaries.set(id, Promise.resolve().then(() => loadCandidates(id))
        .catch(error => {
          summaries.delete(id);
          throw error;
        }));
    }
    return summaries.get(id);
  }

  function typesFor(id) {
    return own(draft.collections, id) ? draft.collections[id] : candidateTypes.get(id) ?? null;
  }

  function setTypes(id, types) {
    evidence.clear({ host: `field-panel-${id}` });
    if (own(draft.collections, id)) {
      change(() => { draft.collections[id] = types; });
    } else {
      evidence.clear({ host: `keys-panel-${id}` });
      const recheck = previews.delete(id);
      candidateTypes.set(id, types);
      draw();
      const row = rowsById.get(id);
      if (recheck) preview(row);
      else loadSubsetProfile(row);
    }
  }

  function refresh() {
    revision++;
    const current = revision;
    error = null;
    exactResult = null;
    previews = new Map();
    const collections = Object.keys(draft.collections);
    if (!collections.length) {
      exact = null;
      draw();
      return;
    }
    const alreadyLoaded = collections.every(id => exact?.collections.has(id));
    if (!alreadyLoaded) exact = null;
    draw();
    if (alreadyLoaded) return;
    loadIndex(collections).then(loaded => {
      if (stale(current)) return;
      exact = loaded;
      draw();
    }).catch(() => {
      if (stale(current)) return;
      error = "Collection data could not be loaded.";
      draw();
    });
  }

  function preview(row) {
    const { id } = row;
    if (previews.has(id)) return;
    const current = revision;
    const types = typesFor(id);
    previews.set(id, { loading: true });
    draw();
    const selections = [...Object.keys(draft.collections), id];
    const loadSummary = loadCandidates && selections.every(key => rowsById.get(key)?.candidates) ? getSummary : null;
    candidatePreview({ id, draft, types, loadIndex, loadSummary }).then(state => {
      if (stale(current) || types !== typesFor(id)) return;
      previews.set(id, state);
      if (state.profile) subsetProfiles.set(id, { types, profile: state.profile });
      draw();
    }).catch(() => {
      if (stale(current) || types !== typesFor(id)) return;
      previews.set(id, { error: true });
      draw();
      loadSubsetProfile(row);
    });
  }

  function setupConnection() {
    const connection = draft.connection ?? { kind: "type" };
    const defaultRole = { type: null, place: draft.placeRole ?? "depicted", person: null, period: null };
    const kind = connection.kind;
    const parts = [selectControl("connection-kind", "Connection", CONNECTIONS, kind, value => change(() => {
      draft.connection = { kind: value, role: defaultRole[value], from: connection.from ?? null, to: connection.to ?? null };
    }))];
    const roleChoices = {
      place: PLACE_ROLES,
      person: [["", "Any person role"], ...Object.entries(personRoles)],
      period: [["", "Choose a dating role"], ...Object.entries(dateRoles)],
    };
    if (roleChoices[kind]) {
      parts.push(selectControl("connection-role", kind === "period" ? "Dating role" : "Role", roleChoices[kind],
        connection.role ?? "", value => change(() => {
          draft.connection = { ...connection, role: value || null };
          if (kind === "place") draft.placeRole = value;
        })));
    }
    if (kind === "period") {
      for (const [key, label] of [["from", "From year"], ["to", "To year"]]) {
        parts.push(h("label", {}, h("span", { text: label }),
          h("input", { type: "number", step: 1, inputmode: "numeric", class: "collection-year",
            "data-key": `connection-${key}`, value: connection[key] ?? "",
            onchange: e => change(() => {
              draft.connection = { ...connection, [key]: Number.isInteger(e.target.valueAsNumber) ? e.target.valueAsNumber : null };
            }) })));
      }
    }
    if (kind === "place" || kind === "person") {
      parts.push(checkbox("connection-proposals", "Include proposed links", draft.includeProposed,
        include => change(() => { draft.includeProposed = include; })));
    }
    return h("section", { class: "collection-connection", "aria-label": "How the collections connect" },
      h("div", { class: "collection-controls" }, parts),
      h("p", { class: "collection-muted", text: "Combined selections need at least one key shared by every selected collection." }));
  }

  function editTypes(row) {
    const id = row.id;
    const types = typesFor(id);
    const categories = typesByRow.get(id);
    if (!categories.length) return null;
    return h("fieldset", { class: "collection-type-picker" },
      h("legend", { text: "Object types" }),
      typeFigure({ row, collectionTypes: categories, selected: types, pictograms: pictograms.get(id), change: (type, checked) => {
        const values = new Set(types ?? []);
        if (checked) values.add(type);
        else values.delete(type);
        setTypes(id, values.size ? [...values] : null);
      } }),
      types !== null && keyedButton(`reset-types-${id}`, "Reset types", () => {
        setTypes(id, null);
        restoreFocus(body, `type-${id}-${types[0] ?? categories[0].id}`);
      }, { class: "collection-type-reset" }));
  }

  function sharedKeys(id, result, loaded, selectable) {
    const initial = Math.min(shownSharedKeys.get(id) ?? PAGE_SIZE, result.shared.size);
    const list = h("ul", { class: "collection-shared-keys", role: "list" });
    const host = `keys-panel-${id}`;
    function appendKeys(from, to) {
      [...result.shared.entries()].slice(from, to).forEach(([key, descriptor]) => {
        const label = labels.get(descriptor.id) ?? descriptor.label;
        const counts = [...descriptor.parts].map(([cid, objects]) =>
          `${names.get(cid)} (${num(objects instanceof Map ? objects.size : objects.count)})`).join(", ");
        const selection = selectable ? checkbox(`shared-${key}`, label, draft.keys?.includes(key) ?? true, checked => {
          const keys = new Set(draft.keys ?? result.shared.keys());
          if (checked) keys.add(key);
          else keys.delete(key);
          change(() => { draft.keys = [...keys]; }, { keepKeys: true });
        }) : h("strong", { text: label });
        const opener = `evidence-${id}-${key}`;
        list.append(h("li", {}, selection, h("span", { class: "collection-muted", text: counts }),
          keyedButton(opener, "Evidence", () => evidence.showKey(host, opener, descriptor, loaded, draft.connection?.kind),
            { "aria-controls": host, "aria-expanded": evidence.expanded(opener), "aria-label": `Evidence for ${label}` })));
      });
    }
    let shown = initial;
    appendKeys(0, shown);
    const more = shown < result.shared.size && keyedButton(`more-keys-${id}`, "Show more shared keys", e => {
      const next = Math.min(shown + PAGE_SIZE, result.shared.size);
      appendKeys(shown, next);
      shown = next;
      shownSharedKeys.set(id, shown);
      if (shown === result.shared.size) {
        list.lastElementChild?.querySelector("button")?.focus();
        e.currentTarget.remove();
      }
    });
    return h("div", { class: "collection-key-list" }, list, more, evidence.anchor(host));
  }

  function explanation(reason) {
    if (draft.connection?.kind === "period" && (!Number.isInteger(draft.connection.from)
      || !Number.isInteger(draft.connection.to) || draft.connection.from > draft.connection.to || !draft.connection.role)) {
      return "Choose a dating role and a valid year range.";
    }
    if (reason === "empty") return "Select at least one object in each collection.";
    return "No qualifying key is shared by every selected collection.";
  }

  function candidate(row, state) {
    const id = row.id;
    const result = state?.result;
    if (!hasWork()) return null;
    if (state?.error) return h("div", { class: "collection-candidate" },
      "Connection preview could not be loaded. ",
      keyedButton(`retry-candidate-${id}`, "Retry", () => {
        previews.delete(id);
        preview(row);
      }));
    const connection = draft.connection;
    if (connection?.kind === "period" && (!connection.role || !Number.isInteger(connection.from)
      || !Number.isInteger(connection.to) || connection.from > connection.to)) {
      return h("p", { class: "collection-candidate collection-muted", text: explanation() });
    }
    if (!result) {
      return h("div", { class: "collection-candidate" },
        keyedButton(`preview-${id}`, state?.loading ? "Checking connection…" : "Check connection",
          () => preview(row), { "aria-disabled": state?.loading ? "true" : null }));
    }
    if (!result.valid) return h("p", { class: "collection-candidate collection-muted",
      "data-key": `connection-result-${id}`, tabindex: -1,
      text: `0 shared keys / ${explanation(result.reason)}` });
    const participants = participantCounts(result, state.summary);
    const counts = participants && [...participants].map(([cid, count]) => `${names.get(cid)} (${num(count)})`).join(", ");
    const count = countOf(result.shared.size, "shared key");
    const countStatus = h("p", { "aria-live": "polite", "data-key": `connection-result-${id}`, tabindex: -1,
      text: counts ? `${count} / participating objects in ${counts}` : `${count} / object counts by key below` });
    async function countParticipants() {
      const current = revision;
      const types = typesFor(id);
      countStatus.textContent = "Counting unique participating objects…";
      try {
        const loaded = await loadIndex([...Object.keys(draft.collections), id]);
        if (stale(current) || types !== typesFor(id)) return;
        const result = candidateSelection(loaded, { ...draft, scope: "full", keys: null }, id, types);
        if (!result.valid) throw new Error("Different compact index and candidate results");
        previews.set(id, { ...state, summary: false, result, index: loaded });
        draw();
      } catch {
        if (countStatus.isConnected) countStatus.textContent = "The participating objects could not be counted.";
      }
    }
    return h("div", { class: "collection-candidate" },
      countStatus,
      !counts && keyedButton(`count-unique-${id}`, "Count unique participating objects", countParticipants),
      sharedKeys(id, result, state.index, false));
  }

  function rowData(row, currentResult) {
    const id = row.id;
    const included = own(draft.collections, id);
    const types = typesFor(id);
    const state = previews.get(id);
    const availableIndex = included ? exact : state?.index;
    let ids = currentResult?.parts.get(id);
    const cached = subsetProfiles.get(id);
    let profile = types && cached?.types === types ? cached.profile : null;
    if (included && types && exact && !profile) {
      ids ??= collectionPart(exact, id, types);
      profile = fieldProfile(exact, ids);
      subsetProfiles.set(id, { types, profile });
    }
    return { included, types, state, availableIndex, ids, profile };
  }

  async function loadSubsetProfile(row) {
    if (own(draft.collections, row.id)) return;
    const { id } = row;
    const { types, profile } = rowData(row);
    if (!types || profile) return;
    subsetErrors.delete(id);
    try {
      let loadedProfile;
      if (!types.length) loadedProfile = { total: 0, fields: {} };
      else if (loadCandidates && row.candidates) loadedProfile = summarizeProfile(await getSummary(id), types);
      else {
        const loaded = await loadIndex([id]);
        loadedProfile = fieldProfile(loaded, collectionPart(loaded, id, types));
      }
      if (signal?.aborted || types !== typesFor(id)) return;
      subsetProfiles.set(id, { types, profile: loadedProfile });
      draw();
    } catch {
      if (signal?.aborted || types !== typesFor(id)) return;
      subsetErrors.set(id, types);
      draw();
    }
  }

  function fieldCoverage(row, data) {
    const { id } = row;
    const { included, types, availableIndex, ids, profile } = data;
    const count = types ? profile?.total : row.count;
    const profileError = types && subsetErrors.get(id) === types;
    const host = `field-panel-${id}`;
    function coverageRow(fieldId, label, present, open) {
      const opener = `field-${id}-${fieldId}`;
      return h("li", {},
        keyedButton(opener, label, () => open(opener),
          { disabled: count == null, "aria-controls": host, "aria-expanded": evidence.expanded(opener),
            "aria-label": count == null ? null : `${label}, ${num(present)} / ${num(count)}` }),
        h("span", { class: "num", "aria-hidden": "true", text: objectShare(present, count) }));
    }
    const fields = catalog.fields.map(source => {
      const field = source.id === "objectType" ? { ...source, label: "Type recorded" } : source;
      const stats = (profile?.fields ?? row.profile)[field.id] ?? { present: 0, resolved: 0 };
      return coverageRow(field.id, field.label, stats.present,
        opener => evidence.showField(host, opener, row, field, stats, count, ids, availableIndex));
    });
    return h("section", { class: "collection-coverage" },
      h("h3", { "data-key": `coverage-title-${id}`, tabindex: -1, text: "Field coverage" }),
      h("ul", { class: "collection-fields", role: "list" }, fields),
      count == null && (profileError || (included && error))
        ? h("p", { class: "collection-muted", text: "Field coverage could not be loaded." }) : null,
      !included && profileError && keyedButton(`retry-profile-${id}`, "Retry loading subset", () => loadSubsetProfile(row)),
      evidence.anchor(host));
  }

  function drawRow(row, currentResult) {
    const { id } = row;
    const data = rowData(row, currentResult);
    const { included, types, state, profile } = data;
    const website = institutionWebsites.get(id);
    const websiteLabel = `Visit ${row.institution || row.name} (opens in a new tab)`;
    const count = types ? profile?.total ?? (types.length < 2 ? row.typeCounts[types[0]] ?? 0 : null) : row.count;
    const hasOpenCount = Number.isInteger(row.fullOpenRecords);
    const sampled = hasOpenCount && catalog.coverageScope === "open-sample";
    const fullTyped = hasOpenCount && catalog.coverageScope === "full-open" && Boolean(types);
    const shownCount = count == null ? `${countOf(row.count, "object")} total` : countOf(count, "object");
    let countLabel = shownCount;
    if (sampled) countLabel += types && count != null
      ? `. ${countOf(row.count, "object")} sampled from ${num(row.fullOpenRecords)} OPEN objects`
      : ` sampled from ${num(row.fullOpenRecords)} OPEN objects`;
    else if (fullTyped && count != null) countLabel += ` in the subset of ${num(row.fullOpenRecords)} OPEN objects`;
    else if (hasOpenCount && catalog.coverageScope === "full-open") countLabel += " in the full OPEN collection";
    return h("article", { class: `collection-row${included ? " collection-row-included" : ""}`,
      "data-collection": id,
      "aria-labelledby": `collection-name-${id}`
    },
      h("div", { class: "collection-identity" },
        h("h2", { id: `collection-name-${id}` }, keyedButton(`selection-${id}`, row.name, () => {
          change(() => {
            if (included) {
              if (types) candidateTypes.set(id, types);
              else candidateTypes.delete(id);
              delete draft.collections[id];
            } else {
              exact = state?.index ?? exact;
              draft.connection ??= { kind: "type", role: null, from: null, to: null };
              draft.collections[id] = types;
            }
          });
        }, { class: "collection-add", "aria-pressed": String(included) })),
        website && h("a", { class: "collection-website", href: website, target: "_blank", rel: "noopener noreferrer",
          "aria-label": websiteLabel, "data-tip": websiteLabel }, icon("external", 16)),
        row.institution && row.institution !== row.name && h("p", { class: "collection-muted", text: row.institution })),
      h("div", { class: "collection-summary" },
      h("div", { class: "collection-object-count num", "aria-label": countLabel, role: "group" },
        h("span", { "aria-hidden": "true", text: shownCount }),
        sampled && h("span", { class: "collection-open-coverage", "aria-hidden": "true",
          text: types && count != null ? `${num(row.count)} sampled from ${num(row.fullOpenRecords)} OPEN objects` : `of ${num(row.fullOpenRecords)} OPEN` }),
        fullTyped && count != null && h("span", { class: "collection-open-coverage", "aria-hidden": "true",
          text: `of ${num(row.fullOpenRecords)} OPEN` }))),
      editTypes(row),
      fieldCoverage(row, data),
      !included && candidate(row, state));
  }

  function footer(currentResult) {
    if (!hasWork() && !isDirty()) return null;
    const valid = currentResult?.valid ?? false;
    const shared = currentResult?.shared.size > 0;
    const subset = new Set();
    if (valid && shared) {
      for (const key of draft.keys ?? currentResult.shared.keys()) {
        const descriptor = currentResult.shared.get(key);
        for (const objects of descriptor?.parts.values() ?? []) {
          for (const id of objects.keys()) subset.add(id);
        }
      }
    }
    const multiple = selectedCount(draft) > 1;
    const count = countOf(currentResult?.ids.size ?? 0, "object");
    const selectedNames = Object.keys(draft.collections).map(id => names.get(id) ?? id);
    const selectionLabel = selectedNames.length <= 2 ? `Selected: ${selectedNames.join(", ")}`
      : `${countOf(selectedNames.length, "collection")} selected`;
    return h("section", { class: "collection-footer", "aria-label": "Open the selected objects" },
      selectedNames.length > 0 && h("div", { class: "collection-selected-names" },
        h("strong", { text: selectionLabel })),
      h("p", { "aria-live": "polite", text: valid ? count
        : error ?? (currentResult ? explanation(currentResult.reason) : hasWork() ? "Checking selection…" : "Choose a collection to open.") }),
      valid && shared && keyedButton("keys-all", "Shared keys", () => {
        showShared = !showShared;
        if (!showShared) evidence.clear({ host: "keys-panel-all" });
        draw();
      }, { "aria-expanded": String(showShared), "aria-controls": "collection-shared-inline" }),
      valid && shared && h("div", { class: "collection-shared-inline", id: "collection-shared-inline",
        hidden: !showShared,
        onkeydown: event => {
          if (event.key !== "Escape") return;
          showShared = false;
          evidence.clear({ host: "keys-panel-all" });
          draw();
          restoreFocus(body, "keys-all");
        } }, showShared && sharedKeys("all", currentResult, exact, true)),
      h("div", { class: "collection-actions" },
        keyedButton("collection-open-full", multiple ? "Open full subsets in Explorer" : "Open selection in Explorer",
          () => commit({ ...draft, scope: "full", keys: null }), { class: "collection-primary", disabled: !valid }),
        multiple && keyedButton("collection-open-shared", subset.size ?
          `Open only objects with a shared connection (${num(subset.size)})` : "Open only objects with a shared connection",
        () => commit({ ...draft, scope: "shared" }), { disabled: !subset.size }),
        keyedButton("collection-cancel", "Cancel", () => {
          const firstId = Object.keys(draft.collections)[0] ?? Object.keys(baseline.collections)[0] ?? rows[0]?.id;
          draft = structuredClone(baseline);
          candidateTypes.clear();
          subsetProfiles.clear();
          subsetErrors.clear();
          shownSharedKeys.clear();
          evidence.clear();
          showShared = false;
          if (previousView) cancel();
          else {
            refresh();
            [...body.querySelectorAll(".collection-add")].find(node => node.dataset.key === `selection-${firstId}`)?.focus();
          }
        }),
        error && keyedButton("collection-retry", "Retry", refresh)));
  }

  function draw() {
    if (signal?.aborted) return;
    const active = body.contains(document.activeElement) ? document.activeElement : null;
    const focus = active?.dataset.key;
    const focusedCard = active?.closest("[data-collection]")?.dataset.collection;
    const result = resultForAll();
    const legend = `1 symbol = ${countOf(unit, "object")}.` + (unit > 1 ? " Partial symbols show remainders." : "");
    const headline = h("header", { class: "collection-head" },
      h("h1", { text: "Collections" }),
      rows.length > 0 && h("p", { class: "collection-pictogram-legend" }, legend,
        h("span", { class: "visually-hidden", text: " Type counts cover the whole collection and can overlap." })));
    const catalogue = h("section", { class: "collection-catalog", "aria-label": "Collection catalogue" },
      h("div", { class: "collection-grid" }, rows.map(row => drawRow(row, result))));
    body.replaceChildren(...[headline,
      rows.length ? catalogue : h("p", { text: "This data release has no collections." }),
      hasWork() && setupConnection(),
      footer(result)].filter(Boolean));
    if (focus && !restoreFocus(body, focus) && focusedCard) {
      if (!restoreFocus(body, `connection-result-${focusedCard}`)) {
        restoreFocus(body, `coverage-title-${focusedCard}`);
      }
    }
  }

  refresh();
  return () => {
    revision++;
    evidence.clear();
  };
}
