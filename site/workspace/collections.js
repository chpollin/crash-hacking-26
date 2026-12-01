import { dateRoles, personRoles, placeRoles, unclassifiedType } from "./labels.js";
import { fold, h, icon, num } from "../shared/dom.js";
import { institutionWebsites } from "./institution-websites.js";
import { candidateSelection, collectionPart, evaluateSelection, fieldProfile, geographyCoverage } from "./selection.js";
import { checkbox, countOf, keyedButton, restoreFocus, selectControl } from "./collection-controls.js";
import { createCollectionEvidence } from "./collection-evidence.js";
import { collectionPictogram, objectShare, pictogramUnit, typeFigure } from "./collection-type-figure.js";
import { candidatePreview, participantCounts } from "./collection-candidates.js";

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
  let connectionResult;
  let error;
  let revision = 0;
  let previews = new Map();
  const summaries = new Map();
  const subsetProfiles = new Map();
  const cards = new Map();
  const coverageByResult = new WeakMap();
  const shownSharedKeys = new Map();
  let showComparison = draft.scope === "shared";
  let compare = showComparison;
  let institutionQuery = "";
  const body = h("div", { class: "collection-page" });
  const grid = h("div", { class: "collection-grid" });
  const catalogue = h("section", { class: "collection-catalog", "aria-label": "Collection catalogue" });
  const noMatches = h("p", { role: "status", hidden: true });
  let summary;
  const rows = [...catalog.collections].sort((a, b) => a.name.localeCompare(b.name, "en"));
  const rowsById = new Map(rows.map(row => [row.id, row]));
  const names = new Map(rows.map(row => [row.id, row.name]));
  const institutionNames = new Map(rows.map(row => [row.id, [fold(row.name), fold(row.institution)]]));
  const registeredTypes = [...catalog.types.filter(type => type.id !== unclassifiedType.id), unclassifiedType];
  const labels = new Map(registeredTypes.map(type => [type.id, type.label]));
  const typesByRow = new Map(rows.map(row =>
    [row.id, registeredTypes.filter(type => row.typeCounts[type.id] > 0)
      .sort((a, b) => row.typeCounts[b.id] - row.typeCounts[a.id] || a.label.localeCompare(b.label, "en"))]));
  const unit = pictogramUnit(rows);
  const legend = `1 symbol = ${countOf(unit, "object")}. Types may overlap.`;
  const legendNode = h("p", { class: "collection-pictogram-legend", text: legend });
  const pictograms = new Map(rows.filter(row => row.count >= unit).map(row =>
    [row.id, new Map(typesByRow.get(row.id).map(type =>
      [type.id, collectionPictogram(type, row.typeCounts[type.id], unit)]))]));
  const hasWork = () => selectedCount(draft) > 0;
  const criterion = () => draft.connection ?? { kind: "type" };
  const isDirty = () => JSON.stringify(draft) !== JSON.stringify(baseline);
  const stale = current => signal?.aborted || current !== revision;
  const evidence = createCollectionEvidence({ root: body, catalog, names, labels, loadIndex, lookup, loadDetail, typesFor });
  const scope = { "open-sample": "OPEN sample", "full-open": "full OPEN export" }[catalog.coverageScope];
  const headline = h("header", { class: "collection-head" },
    h("h1", { text: "Collections" }),
    h("p", { class: "collection-muted", text: [countOf(rows.length, "collection"), scope].filter(Boolean).join(", ") }),
    rows.length > 0 && h("div", { class: "collection-catalog-tools" },
      h("label", {}, h("span", { text: "Filter by institution" }),
        h("input", { type: "search", "data-key": "institution-filter",
          oninput: event => {
            institutionQuery = event.target.value;
            draw();
          } }))));
  catalogue.append(legendNode, grid, noMatches);
  body.append(headline, catalogue);
  container.replaceChildren(body);

  function clearConnectionEvidence() {
    evidence.clear({ host: "keys-panel-all" });
    for (const id of rowsById.keys()) evidence.clear({ host: `keys-panel-${id}` });
  }

  function resetComparison() {
    draft.keys = null;
    compare = false;
    connectionResult = null;
    shownSharedKeys.clear();
    clearConnectionEvidence();
  }

  function change(update, { keepKeys = false } = {}) {
    update();
    if (keepKeys) {
      connectionResult = null;
      draw();
      return;
    }
    resetComparison();
    refresh();
  }

  function resultForAll() {
    if (!exact) return null;
    exactResult ??= evaluateSelection(exact, { ...draft, scope: "full", keys: null });
    return exactResult;
  }

  function resultForConnection() {
    if (!exact || !compare || selectedCount(draft) < 2) return null;
    connectionResult ??= criterionIssue()
      ? { valid: false, shared: new Map(), reason: "period" }
      : evaluateSelection(exact, { ...draft, connection: criterion(), scope: "shared" });
    return connectionResult;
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
    return own(draft.collections, id) ? draft.collections[id] : null;
  }

  function setTypes(id, types) {
    evidence.clear({ host: `field-panel-${id}` });
    change(() => {
      if (types?.length === 0) delete draft.collections[id];
      else draft.collections[id] = types;
    });
  }

  function refresh() {
    revision++;
    const current = revision;
    error = null;
    exactResult = null;
    connectionResult = null;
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
    const pending = { loading: true };
    previews.set(id, pending);
    draw();
    const selections = [...Object.keys(draft.collections), id];
    const loadSummary = loadCandidates && selections.every(key => rowsById.get(key)?.candidates) ? getSummary : null;
    candidatePreview({ id, draft: { ...draft, connection: criterion() }, types, loadIndex, loadSummary }).then(state => {
      if (stale(current) || previews.get(id) !== pending) return;
      previews.set(id, state);
      draw();
    }).catch(() => {
      if (stale(current) || previews.get(id) !== pending) return;
      previews.set(id, { error: true });
      draw();
    });
  }

  function setupConnection() {
    const connection = criterion();
    const defaultRole = { type: null, place: draft.placeRole ?? "depicted", person: null, period: null };
    const kind = connection.kind;
    const parts = [selectControl("connection-kind", "Connection criterion", CONNECTIONS, kind, value => change(() => {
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
            oninput: e => {
              draft.connection = { ...criterion(), [key]: Number.isInteger(e.target.valueAsNumber) ? e.target.valueAsNumber : null };
              resetComparison();
              previews = new Map();
              const status = body.querySelector(".collection-comparison-status");
              if (status) status.textContent = "";
              const shared = body.querySelector(".collection-shared-inline");
              if (shared) shared.hidden = true;
              drawCatalogue(resultForAll());
            } })));
      }
    }
    if (kind === "place" || kind === "person" || kind === "period") {
      parts.push(checkbox("connection-proposals", "Include proposed links", draft.includeProposed,
        include => change(() => { draft.includeProposed = include; })));
    }
    return h("div", { class: "collection-connection" },
      h("div", { class: "collection-controls" }, parts));
  }

  function editTypes(row) {
    const id = row.id;
    const types = typesFor(id);
    const categories = typesByRow.get(id);
    if (!categories.length) return null;
    const selected = own(draft.collections, id) ? types ?? categories.map(type => type.id) : [];
    return h("fieldset", { class: "collection-type-picker" },
      h("legend", { text: "Object types" }),
      typeFigure({ row, collectionTypes: categories, selected, pictograms: pictograms.get(id), change: (type, checked) => {
        const values = new Set(selected);
        if (checked) values.add(type);
        else values.delete(type);
        setTypes(id, values.size === categories.length ? null : categories.map(type => type.id).filter(id => values.has(id)));
      } }),
      types !== null && keyedButton(`reset-types-${id}`, "Select all types", () => {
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
          keyedButton(opener, "Evidence", () => evidence.showKey(host, opener, descriptor, loaded, criterion().kind),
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

  function criterionIssue() {
    const { kind, from, to, role } = criterion();
    return kind === "period" && (!Number.isInteger(from) || !Number.isInteger(to) || from > to || !role);
  }

  function explanation(reason) {
    if (reason === "period" || criterionIssue()) return "Choose a dating role and a valid year range.";
    if (reason === "empty") return "Select at least one object in each collection.";
    return "No qualifying key is shared by every selected collection.";
  }

  function candidate(row, state) {
    const id = row.id;
    const result = state?.result;
    if (!hasWork() || !showComparison || row.count === 0) return null;
    if (state?.error) return h("div", { class: "collection-candidate" },
      "Connection preview could not be loaded. ",
      keyedButton(`retry-candidate-${id}`, "Retry", () => {
        previews.delete(id);
        preview(row);
      }));
    if (criterionIssue()) {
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
        if (stale(current) || previews.get(id) !== state) return;
        const result = candidateSelection(loaded, { ...draft, connection: criterion() }, id, types);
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
    let ids = currentResult?.parts.get(id);
    const cached = subsetProfiles.get(id);
    let profile = types && cached?.types === types ? cached.profile : null;
    if (included && types && exact && !profile) {
      ids ??= collectionPart(exact, id, types);
      profile = fieldProfile(exact, ids);
      subsetProfiles.set(id, { types, profile });
    }
    return { included, types, state, profile };
  }

  function fieldCoverage(row, data) {
    const { id } = row;
    const { included, types, profile } = data;
    const count = types ? profile?.total : row.count;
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
      return coverageRow(field.id, field.label, stats.present, opener => {
        const availableIndex = exact?.collections.has(id) ? exact : previews.get(id)?.index;
        const ids = resultForAll()?.parts.get(id);
        evidence.showField(host, opener, row, field, stats, count, ids, availableIndex);
      });
    });
    return h("section", { class: "collection-coverage" },
      h("h3", { "data-key": `coverage-title-${id}`, tabindex: -1, text: "Field coverage" }),
      h("ul", { class: "collection-fields", role: "list" }, fields),
      count == null && included && error
        ? h("p", { class: "collection-muted", text: "Field coverage could not be loaded." }) : null,
      evidence.anchor(host));
  }

  function drawRow(row, data) {
    const { id } = row;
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
    const collectionCheck = h("input", { type: "checkbox", checked: included && types === null,
      disabled: row.count === 0, "data-key": `selection-${id}`,
      onchange: event => {
        if (event.target.checked) {
          exact = previews.get(id)?.index ?? exact;
          setTypes(id, null);
        } else setTypes(id, []);
      } });
    collectionCheck.indeterminate = included && types !== null;
    return h("article", { class: `collection-row${included ? " collection-row-included" : ""}`,
      "data-collection": id,
      "aria-labelledby": `collection-name-${id}`
    },
      h("div", { class: "collection-identity" },
        h("h2", { id: `collection-name-${id}` },
          h("label", { class: "collection-add" }, collectionCheck, h("span", { text: row.name }))),
        website && h("a", { class: "collection-website", href: website, target: "_blank", rel: "noopener noreferrer",
          "data-key": `website-${id}`,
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

  function comparison() {
    const multiple = selectedCount(draft) > 1;
    const result = resultForConnection();
    const shared = result?.shared.size > 0;
    const status = shared ? `${countOf(result.shared.size, "shared key")}, ${countOf(result.ids.size, "unique object")}`
      : result ? explanation(result.reason) : "";
    return h("div", { class: "collection-compare" },
      keyedButton("connection-toggle", "Compare by shared connection", () => {
        showComparison = !showComparison;
        if (!showComparison) clearConnectionEvidence();
        draw();
      }, { "aria-expanded": String(showComparison), "aria-controls": "collection-comparison" }),
      h("div", { id: "collection-comparison", hidden: !showComparison,
        onkeydown: event => {
          if (event.key !== "Escape" || event.defaultPrevented) return;
          showComparison = false;
          clearConnectionEvidence();
          draw();
          restoreFocus(body, "connection-toggle");
        } }, showComparison && [
        setupConnection(),
        multiple && keyedButton("connection-compare", "Find shared connections", () => {
          compare = true;
          draw();
        }, { disabled: !exact }),
        !multiple && h("p", { class: "collection-muted", text: "Select a second collection to compare." }),
        h("p", { class: "collection-comparison-status", "aria-live": "polite", text: status }),
        shared && h("div", { class: "collection-shared-inline" },
          result.valid && plottedCoverage({ ...draft, connection: criterion(), scope: "shared" }, result),
          sharedKeys("all", result, exact, true),
          keyedButton("collection-open-shared", "Open connected objects in Explorer",
            () => commit({ ...draft, connection: criterion(), scope: "shared" }), { disabled: !result.valid })),
      ]));
  }

  function plottedCoverage(work, result) {
    if (!coverageByResult.has(result)) coverageByResult.set(result, geographyCoverage(exact, work, result));
    const { map, cube } = coverageByResult.get(result);
    return h("p", { class: "collection-view-coverage collection-muted",
      text: `Map: ${num(map)}, Space-time cube: ${num(cube)}` });
  }

  function footer(currentResult, visibleIds) {
    if (!hasWork() && !isDirty() && !previousView) return null;
    const valid = currentResult?.valid ?? false;
    const count = countOf(currentResult?.ids.size ?? 0, "object");
    const selectedIds = Object.keys(draft.collections);
    const selectedNames = selectedIds.map(id => names.get(id) ?? id);
    const hiddenIds = selectedIds.filter(id => !visibleIds.has(id));
    const selectionLabel = selectedNames.length <= 2 && selectedNames.length
      ? `Selected: ${selectedNames.join(", ")}` : `${countOf(selectedNames.length, "collection")} selected`;
    return h("section", { class: "collection-footer", "aria-label": "Open the selected objects" },
      selectedNames.length > 0 && h("div", { class: "collection-selected-names" },
        h("strong", { text: selectionLabel }),
        hiddenIds.length > 0 && h("div", { class: "collection-actions" }, hiddenIds.map(id =>
          keyedButton(`remove-hidden-${id}`, `Remove ${names.get(id) ?? id}`, () => {
            setTypes(id, []);
            if (!hiddenIds.some(other => other !== id && restoreFocus(body, `remove-hidden-${other}`))) {
              restoreFocus(body, "institution-filter");
            }
          })))),
      hasWork() && h("p", { "aria-live": "polite", text: valid ? count
        : error ?? (currentResult ? "No objects selected." : "Loading selection…") }),
      valid && plottedCoverage({ ...draft, scope: "full" }, currentResult),
      h("div", { class: "collection-actions" },
        hasWork() && keyedButton("collection-open-full", "Open selected objects in Explorer",
          () => commit({ ...draft, scope: "full", keys: null }), { class: "collection-primary", disabled: !valid }),
        (isDirty() || previousView) && keyedButton("collection-cancel", "Cancel", () => {
          const firstId = Object.keys(draft.collections)[0] ?? Object.keys(baseline.collections)[0] ?? rows[0]?.id;
          draft = structuredClone(baseline);
          subsetProfiles.clear();
          shownSharedKeys.clear();
          evidence.clear();
          showComparison = draft.scope === "shared";
          compare = showComparison;
          if (previousView) cancel();
          else {
            refresh();
            if (!restoreFocus(body, `selection-${firstId}`)) restoreFocus(body, "institution-filter");
          }
        }),
        error && keyedButton("collection-retry", "Retry", refresh)),
      hasWork() && comparison());
  }

  function drawCatalogue(result) {
    const query = fold(institutionQuery.trim());
    const visible = rows.filter(row => institutionNames.get(row.id).some(name => name.includes(query)));
    const visibleIds = new Set(visible.map(row => row.id));
    for (const card of [...grid.children]) {
      const id = card.dataset.collection;
      if (visibleIds.has(id)) continue;
      evidence.clear({ host: `field-panel-${id}` });
      evidence.clear({ host: `keys-panel-${id}` });
      card.remove();
    }
    let position = grid.firstElementChild;
    for (const row of visible) {
      const { id } = row;
      const data = rowData(row, result);
      const showCandidate = !data.included && hasWork() && showComparison && row.count > 0;
      const state = [data.included, data.types, data.profile, data.types && !data.profile && error,
        showCandidate, showCandidate && criterionIssue(), showCandidate && data.state];
      let entry = cards.get(id);
      if (!entry || state.some((value, i) => value !== entry.state[i])) {
        const node = drawRow(row, data);
        grid.insertBefore(node, position);
        entry?.node.remove();
        entry = { node, state };
        cards.set(id, entry);
      } else if (entry.node !== position) {
        grid.insertBefore(entry.node, position);
      }
      position = entry.node.nextElementSibling;
    }
    legendNode.hidden = !visible.length;
    noMatches.hidden = Boolean(visible.length);
    const message = visible.length ? "" : rows.length ? "No matching institutions." : "This data release has no collections.";
    if (noMatches.textContent !== message) noMatches.textContent = message;
    return visibleIds;
  }

  function draw() {
    if (signal?.aborted) return;
    const active = body.contains(document.activeElement) ? document.activeElement : null;
    const focus = active?.dataset.key;
    const focusedCard = active?.closest("[data-collection]")?.dataset.collection;
    const result = resultForAll();
    const visibleIds = drawCatalogue(result);
    const nextSummary = footer(result, visibleIds);
    if (summary && nextSummary) summary.replaceWith(nextSummary);
    else if (nextSummary) body.insertBefore(nextSummary, catalogue);
    else summary?.remove();
    summary = nextSummary;
    if (focus && document.activeElement !== active && !restoreFocus(body, focus) && focusedCard) {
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
