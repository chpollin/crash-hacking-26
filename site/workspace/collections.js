import { dateRoles, personRoles, placeRoles, roleLabel, unclassifiedType } from "./labels.js";
import { h, num, safeUrl } from "../shared/dom.js";
import { candidateSelection, collectionPart, evaluateCandidateSummaries, evaluateSelection, fieldProfile } from "./selection.js";

const OBJECT_GLYPHS = {
  photo: "M2 3h12v10H2z M3 11l3-3 2 2 2-3 3 4 M5 6h.1",
  photograph: "M2 3h12v10H2z M3 11l3-3 2 2 2-3 3 4 M5 6h.1",
  image: "M2 3h12v10H2z M3 11l3-3 2 2 2-3 3 4 M5 6h.1",
  text: "M4 2h6l2 2v10H4z M6 7h4 M6 10h4",
  letter: "M2 4h12v8H2z M2 4l6 4 6-4",
  postcard: "M2 4h12v8H2z M8 5v6 M4 7h2 M4 9h2 M11 6h1",
  drawing: "M3 13l1-4 7-7 3 3-7 7-4 1z M4 9l3 3",
  print: "M3 2h10v12H3z M5 5h6 M5 8h6 M5 11h6",
  book: "M2 3h5l1 1 1-1h5v9H9l-1 1-1-1H2z M8 4v9",
  poster: "M1 3h14 M1 13h14 M3 3v10 M13 3v10 M5 6h6 M5 9h6",
  map: "M2 4l4-1 4 1 4-1v9l-4 1-4-1-4 1z M6 3v9 M10 4v9",
  painting: "M2 2h12v12H2z M4 4h8v8H4z M5 10l2-2 2 2 2-3",
  specimen: "M3 12c0-5 3-8 10-9 0 6-4 9-10 9z M3 13l6-6",
  sound: "M3 9h3l4 4V3L6 7H3z M12 6l1 2-1 2",
  video: "M2 4h8v8H2z M10 7l4-3v8l-4-3",
  object: "M8 2 2 5v6l6 3 6-3V5z M2 5l6 3 6-3 M8 8v6",
  undetermined: "M4 2h8l2 2v8l-2 2H4l-2-2V4z M6 6a2 2 0 1 1 3 2l-1 1 M8 11h.1",
};

const CONNECTIONS = [
  ["type", "Same object type"],
  ["place", "Shared place"],
  ["person", "Shared person"],
  ["period", "Both represented in the selected period"],
];
const PLACE_ROLES = ["depicted", "creation", "current", "publication"].map(id => [id, placeRoles[id]]);
const connectionRoles = { person: personRoles, place: placeRoles, period: dateRoles };
const countOf = (count, label) => `${num(count)} ${label}${count === 1 ? "" : "s"}`;
const selectedCount = (draft) => Object.keys(draft.collections).length;
const own = (obj, key) => Object.hasOwn(obj, key);
const MAX_GLYPHS = 8;
const PAGE_SIZE = 12;

function svg(tag, attributes, children = []) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

function summarizeProfile(summary, types) {
  const profile = { total: 0, fields: Object.create(null), types: Object.create(null) };
  const wanted = new Set(types);
  for (const group of summary.profiles) {
    const membership = group.types.length ? group.types : ["undetermined"];
    if (!membership.some(id => wanted.has(id))) continue;
    profile.total += group.count;
    for (const id of membership) profile.types[id] = (profile.types[id] ?? 0) + group.count;
    for (const [id, stats] of Object.entries(group.profile)) {
      const field = profile.fields[id] ??= { present: 0, resolved: 0 };
      field.present += stats.present;
      field.resolved += stats.resolved;
      field.example ??= stats.example;
    }
  }
  return profile;
}

function typeGlyph(path, fraction) {
  function shape() {
    return svg("path", { d: path, fill: "none", stroke: "currentColor", "stroke-width": 1.65,
      "stroke-linecap": "round", "stroke-linejoin": "round" });
  }
  const glyph = svg("svg", { viewBox: "0 0 16 16", width: 14, height: 14, "aria-hidden": "true" }, [shape()]);
  if (fraction < 1) {
    const filled = svg("g", { class: "collection-glyph-fill" }, [shape()]);
    filled.style.clipPath = `inset(0 ${100 - fraction * 100}% 0 0)`;
    glyph.classList.add("collection-glyph-part");
    glyph.append(filled);
  }
  return glyph;
}

function typeFigure(catalog, collectionTypes, counts, pending) {
  if (pending) return h("span", { class: "collection-muted", text: "Updating…" });
  return h("ul", { class: "collection-types", role: "list" }, collectionTypes.map(type => {
    const count = counts[type.id] ?? 0;
    const units = count / catalog.pictogramUnit;
    const marks = Array.from({ length: Math.min(MAX_GLYPHS, Math.ceil(units)) }, (_, i) =>
      typeGlyph(OBJECT_GLYPHS[type.icon] ?? OBJECT_GLYPHS[type.id] ?? OBJECT_GLYPHS.object,
        Math.min(1, units - i)));
    if (units > MAX_GLYPHS) marks.push(h("span", { text: "…" }));
    return h("li", {},
      h("span", { text: type.label }),
      h("span", { class: "collection-glyphs", "aria-hidden": "true" }, marks),
      h("span", { class: "num", text: num(count) }));
  }));
}

function keyedButton(key, label, action, attrs = {}) {
  return h("button", { type: "button", "data-key": key, onclick: action, ...attrs }, label);
}

function selectControl(key, label, choices, value, action) {
  return h("label", {}, h("span", { text: label }),
    h("select", { "data-key": key, onchange: e => action(e.target.value) },
      choices.map(([id, name]) => h("option", { value: id, selected: id === value, text: name }))));
}

function checkbox(key, label, checked, action) {
  return h("label", { class: "collection-check" },
    h("input", { type: "checkbox", checked, "data-key": key, onchange: e => action(e.target.checked) }), label);
}

function evidenceText(claim, catalog, kind) {
  const mapping = catalog.mappings?.find(entry => entry.type === claim.id);
  if (claim.id && Object.keys(claim).every(key => key === "id" || key === "label")) {
    return mapping?.ruleId ?? catalog.mappingVersion;
  }
  if (Number.isInteger(claim.start) && Number.isInteger(claim.end)) {
    const date = claim.start === claim.end ? claim.start : `${claim.start}–${claim.end}`;
    return `${date}, ${roleLabel(dateRoles, claim.role)}`;
  }
  return [roleLabel(connectionRoles[kind] ?? placeRoles, claim.role), claim.origin && `source ${claim.origin}`,
    claim.status && `statement ${claim.status}`, claim.identityStatus && `identity ${claim.identityStatus}`,
    claim.review === true ? "Human reviewed" : claim.review === false ? "Awaiting human review" : claim.review]
    .filter(Boolean).join(" / ");
}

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
  const openPanels = new Set();
  const candidateTypes = new Map();
  const subsetProfiles = new Map();
  const subsetErrors = new Map();
  const shownSharedKeys = new Map();
  let inspectionKey;
  const inspectionDialog = h("dialog", { class: "collection-dialog collection-inspection",
    "aria-labelledby": "collection-inspection-title" });
  const fieldDialog = h("dialog", { class: "collection-dialog", "aria-labelledby": "collection-dialog-title" });
  const body = h("div", { class: "collection-page" });
  const rows = [...catalog.collections].sort((a, b) => a.name.localeCompare(b.name, "en"));
  const rowsById = new Map(rows.map(row => [row.id, row]));
  const names = new Map(rows.map(row => [row.id, row.name]));
  const registeredTypes = [...catalog.types.filter(type => type.id !== unclassifiedType.id), unclassifiedType];
  const labels = new Map(registeredTypes.map(type => [type.id, type.label]));
  const typesByRow = new Map(rows.map(row =>
    [row.id, registeredTypes.filter(type => row.typeCounts[type.id] > 0)]));
  const hasWork = () => selectedCount(draft) > 0;
  const isDirty = () => JSON.stringify(draft) !== JSON.stringify(baseline);
  const stale = current => signal?.aborted || current !== revision;
  container.replaceChildren(body, inspectionDialog, fieldDialog);

  function restoreFocus(root, key) {
    const target = key ? [...root.querySelectorAll("[data-key]")].find(node => node.dataset.key === key) : null;
    target?.focus({ preventScroll: true });
    return Boolean(target);
  }

  inspectionDialog.addEventListener("close", () => {
    if (inspectionDialog.open) return;
    restoreFocus(body, inspectionKey === "all" ? "keys-all" : `profile-${inspectionKey}`);
    inspectionKey = null;
  });

  function change(update, { keepKeys = false } = {}) {
    update();
    if (!keepKeys) {
      draft.keys = null;
      shownSharedKeys.clear();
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
    if (own(draft.collections, id)) {
      change(() => { draft.collections[id] = types; });
    } else {
      candidateTypes.set(id, types);
      refresh({ recheck: previews.has(id) ? rowsById.get(id) : null });
    }
  }

  function refresh({ recheck } = {}) {
    revision++;
    const current = revision;
    error = null;
    exactResult = null;
    previews = new Map();
    const collections = Object.keys(draft.collections);
    if (!collections.length) {
      exact = null;
      draw();
      loadInspectionProfile();
      return;
    }
    const alreadyLoaded = collections.every(id => exact?.collections.has(id));
    if (!alreadyLoaded) exact = null;
    draw();
    if (recheck) preview(recheck);
    else loadInspectionProfile();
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
    previews.set(id, { loading: true });
    drawInspection();
    async function readPreview() {
      const types = typesFor(id);
      const collections = { ...draft.collections, [id]: types };
      const selections = Object.keys(collections);
      const currentWork = { ...draft, scope: "full", keys: null };
      if (loadCandidates && selections.every(key => rowsById.get(key)?.candidates)) {
        const data = new Map(await Promise.all(selections.map(async key => [key, await getSummary(key)])));
        const result = evaluateCandidateSummaries(data, { ...currentWork, collections });
        if (result.reason === "incomplete") throw new Error("Incomplete connection summary");
        return { result, summary: true, profile: types ? summarizeProfile(data.get(id), types) : null };
      }
      const loaded = await loadIndex(selections);
      const result = candidateSelection(loaded, currentWork, id, types);
      const profile = types ? fieldProfile(loaded, collectionPart(loaded, id, types)) : null;
      return { result, index: loaded, profile };
    }
    readPreview().then(state => {
      if (stale(current)) return;
      previews.set(id, state);
      if (state.profile) subsetProfiles.set(id, { types: typesFor(id), profile: state.profile });
      draw();
    }).catch(() => {
      if (stale(current)) return;
      previews.set(id, { error: true });
      drawInspection();
      if (inspectionKey === id) loadInspectionProfile();
    });
  }

  function closePanel() {
    fieldDialog.close();
  }

  let evidenceOrigin;
  fieldDialog.addEventListener("close", () => {
    if (inspectionDialog.open && !fieldDialog.open) restoreFocus(inspectionDialog, evidenceOrigin);
  });

  function detailsDialog(title, source) {
    evidenceOrigin = document.activeElement?.dataset.key;
    fieldDialog.replaceChildren(h("h2", { id: "collection-dialog-title", text: title }), source,
      keyedButton("collection-dialog-close", "Close", closePanel, { autofocus: true }));
    if (!fieldDialog.open) fieldDialog.showModal();
  }

  function objectSource(detail, title) {
    const href = safeUrl(detail?.sourceUrl ?? detail?.kulturpoolUrl ?? detail?.source ?? detail?.url);
    return href ? h("a", { href, text: detail.title ?? title }) : h("span", { text: title });
  }

  function evidenceSource(id, row, detail, sourceField, value) {
    return h("div", { class: "collection-example" },
      h("p", { class: "collection-muted", text: sourceField ?? "" }),
      h("p", { text: value }),
      objectSource(detail, row?.title ?? id));
  }

  async function showField(row, field, stats, selected, activeIndex) {
    const resolvedLabel = field.id === "date" ? "with a normalized date" : "with a resolved entity";
    const source = h("div", {},
      h("p", { text: `Role / ${roleLabel(field.id === "date" ? dateRoles : connectionRoles[field.id] ?? placeRoles, field.role)}` }),
      h("p", { text: `Source fields / ${(field.sources ?? []).join(", ")}` }),
      h("p", { text: `${countOf(stats.present, "object")} with a value, ${num(stats.resolved)} ${resolvedLabel}` }));
    if (!stats.present) return detailsDialog(field.label, source);
    const example = stats.example;
    const output = h("div", { "aria-live": "polite", text: "Loading an original value…" });
    source.append(output);
    detailsDialog(field.label, source);
    async function load() {
      try {
        let object = example?.id && (activeIndex?.objects.get(example.id) ?? (await lookup?.([example.id]))?.[0]);
        if (!object) {
          const usedIndex = activeIndex ?? await loadIndex([row.id]);
          const ids = selected ?? collectionPart(usedIndex, row.id, typesFor(row.id));
          const id = [...ids].find(id => usedIndex.objects.get(id)?.fields.includes(field.id));
          object = usedIndex.objects.get(id);
        }
        const detail = await loadDetail(object);
        const original = detail.fieldExamples?.[field.id] ?? example;
        if (!output.isConnected) return;
        const sourceField = original?.sourceField ?? field.sources?.find(key => detail.originalFields?.[key] != null);
        const raw = original?.value ?? detail.originalFields?.[sourceField];
        const value = Array.isArray(raw) ? raw[0] : raw;
        const display = typeof value === "string" ? value : value == null ? "Original value unavailable" : JSON.stringify(value);
        output.replaceChildren(evidenceSource(object.id, object, detail, sourceField, display));
      } catch {
        if (output.isConnected) output.replaceChildren("The original value could not be loaded.",
          keyedButton("retry-field", "Retry", load));
      }
    }
    load();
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
    return h("fieldset", {},
    h("legend", { text: "Choose object types" }),
    h("div", { class: "collection-type-options" },
      checkbox(`whole-${id}`, "Whole collection", types === null, whole => setTypes(id, whole ? null : [])),
      typesByRow.get(id).map(type => checkbox(`type-${id}-${type.id}`, type.label,
        types?.includes(type.id) ?? false, checked => {
          const values = new Set(types ?? []);
          if (checked) values.add(type.id);
          else values.delete(type.id);
          setTypes(id, [...values]);
        }))));
  }

  function evidenceDialog(descriptor, loaded) {
    const content = h("div");
    for (const [cid, objects] of descriptor.parts) {
      const entries = objects instanceof Map
        ? objects.entries() : objects.examples.map(example => [example.id, example.claims]).values();
      const count = objects instanceof Map ? objects.size : objects.count;
      const list = h("ul", { class: "collection-evidence", role: "list" });
      const more = keyedButton(`more-${cid}`, "Show more objects", nextPage);
      function nextPage() {
        for (let i = 0; i < PAGE_SIZE; i++) {
          const item = entries.next();
          if (item.done) {
            if (document.activeElement === more) list.lastElementChild?.querySelector("button")?.focus();
            more.remove();
            break;
          }
          const [id, evidence] = item.value;
          const object = loaded?.objects.get(id);
          const source = h("div");
          async function getSource() {
            source.textContent = "Loading object source…";
            try {
              const record = object ?? (await lookup([id]))[0];
              const detail = await loadDetail(record);
              const typeRules = (detail.typeEvidence ?? []).filter(entry => entry.type === descriptor.id
                || entry.typeId === descriptor.id || entry.id === descriptor.id);
              if (source.isConnected) source.replaceChildren(objectSource(detail, id),
                ...typeRules.map(entry => h("p", { text: [entry.sourceField, entry.sourceValue ?? entry.value, entry.ruleId]
                  .filter(Boolean).join(" / ") })));
            } catch {
              if (source.isConnected) source.replaceChildren("Object source could not be loaded. ",
                keyedButton(`retry-source-${id}`, "Retry", getSource));
            }
          }
          list.append(h("li", {}, h("strong", { text: object?.title ?? id }),
            evidence.map(claim => h("p", { text: evidenceText(claim, catalog, draft.connection?.kind) })),
            keyedButton(`source-${id}`, "Show object source", getSource), source));
        }
      }
      content.append(h("section", {}, h("h3", { text: `${names.get(cid)} (${num(count)})` }),
        !(objects instanceof Map) && h("p", { class: "collection-muted", text: "Examples from the source records" }), list, more));
      nextPage();
    }
    detailsDialog(labels.get(descriptor.id) ?? descriptor.label, content);
  }

  function sharedKeys(id, result, loaded, selectable) {
    const initial = Math.min(shownSharedKeys.get(id) ?? PAGE_SIZE, result.shared.size);
    const list = h("ul", { class: "collection-shared-keys", role: "list" });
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
        list.append(h("li", {}, selection, h("span", { class: "collection-muted", text: counts }),
          keyedButton(`evidence-${id}-${key}`, "Evidence", () => evidenceDialog(descriptor, loaded))));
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
    return h("div", {}, list, more);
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
      text: `0 shared keys / ${explanation(result.reason)}` });
    const shared = [...result.shared.values()];
    const completeCounts = !state.summary || shared.length === 1;
    const participantCounts = new Map([...result.parts].map(([cid]) => [cid, new Set()]));
    if (!state.summary) {
      for (const descriptor of shared) {
        for (const [cid, objects] of descriptor.parts) {
          for (const id of objects.keys()) participantCounts.get(cid).add(id);
        }
      }
    }
    const counts = completeCounts && [...result.parts.keys()].map(cid => {
      const count = state.summary ? shared[0].parts.get(cid).count : participantCounts.get(cid).size;
      return `${names.get(cid)} (${num(count)})`;
    }).join(", ");
    const count = countOf(result.shared.size, "shared key");
    const countStatus = h("p", { "aria-live": "polite",
      text: completeCounts ? `${count} / participating objects in ${counts}` : `${count} / object counts by key below` });
    async function countParticipants() {
      const current = revision;
      countStatus.textContent = "Counting unique participating objects…";
      try {
        const loaded = await loadIndex([...Object.keys(draft.collections), id]);
        if (stale(current)) return;
        const result = candidateSelection(loaded, { ...draft, scope: "full", keys: null }, id, typesFor(id));
        if (!result.valid) throw new Error("Different compact index and candidate results");
        previews.set(id, { ...state, summary: false, result, index: loaded });
        drawInspection();
      } catch {
        if (countStatus.isConnected) countStatus.textContent = "The participating objects could not be counted.";
      }
    }
    return h("div", { class: "collection-candidate" },
      countStatus,
      !completeCounts && keyedButton(`count-unique-${id}`, "Count unique participating objects", countParticipants),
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

  function inspect(key) {
    inspectionKey = key;
    drawInspection();
    loadInspectionProfile();
    inspectionDialog.showModal();
  }

  async function loadInspectionProfile() {
    const row = rowsById.get(inspectionKey);
    if (!row || own(draft.collections, row.id)) return;
    const { id } = row;
    const { types, profile } = rowData(row);
    if (!types || profile) return;
    subsetErrors.delete(id);
    try {
      let loadedProfile;
      if (loadCandidates && row.candidates) loadedProfile = summarizeProfile(await getSummary(id), types);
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
      drawInspection();
    }
  }

  function drawInspection() {
    if (!inspectionKey || signal?.aborted) return;
    const focus = inspectionDialog.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    const scrollTop = inspectionDialog.scrollTop;
    const result = resultForAll();
    const row = rowsById.get(inspectionKey);
    const title = row?.name ?? "Shared keys";
    inspectionDialog.replaceChildren(
      h("h2", { id: "collection-inspection-title", text: title }),
      keyedButton("collection-inspection-close", "Close", () => inspectionDialog.close(), { autofocus: true }),
      row ? collectionDetails(row, result) :
        result?.shared.size ? sharedKeys("all", result, exact, true) : h("p", { text: "No shared keys available." }));
    if (focus && !restoreFocus(inspectionDialog, focus)) restoreFocus(inspectionDialog, "collection-inspection-close");
    inspectionDialog.scrollTop = scrollTop;
  }

  function collectionDetails(row, result) {
    const { id } = row;
    const { included, types, state, availableIndex, ids, profile } = rowData(row, result);
    const count = types ? profile?.total : row.count;
    const profileError = types && subsetErrors.get(id) === types;
    const pending = Boolean(types && !profile && !profileError && !(included && error));
    function fieldRows(fields) {
      return h("ul", { class: "collection-fields", role: "list" }, fields.map(field => {
        const stats = (profile?.fields ?? row.profile)[field.id] ?? { present: 0, resolved: 0 };
        return h("li", {},
          keyedButton(`field-${id}-${field.id}`, field.label, () => showField(row, field, stats, ids, availableIndex)),
          h("span", { class: "num", text: `${num(stats.present)} / ${num(count)}` }),
          h("meter", { min: 0, max: count, value: stats.present, "aria-label": field.label }));
      }));
    }
    return h("div", {},
      h("div", { class: "collection-detail-content" },
        h("section", {}, h("h3", { text: "Object types" }),
          count == null && !pending ? h("p", { text: "Object type counts could not be loaded." }) :
            typeFigure(catalog, typesByRow.get(id), profile?.types ?? row.typeCounts, pending)),
        h("section", {}, h("h3", { text: "Field coverage" }),
          pending ? h("p", { class: "collection-muted", text: "Updating field coverage…" }) :
            count == null ? h("p", { text: "Field coverage could not be loaded." }) :
              !count ? h("p", { text: "No subset selected" }) : fieldRows(catalog.fields))),
      editTypes(row),
      !included && profileError && keyedButton(`retry-profile-${id}`, "Retry loading subset", loadInspectionProfile),
      !included && candidate(row, state));
  }

  function drawRow(row, currentResult) {
    const { id } = row;
    const { included, types, state, profile } = rowData(row, currentResult);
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
    const typeCounts = profile?.types ?? (types && count != null
      ? Object.fromEntries(types.map(type => [type, row.typeCounts[type]]))
      : row.typeCounts);
    const leadingTypes = typesByRow.get(id).filter(type => typeCounts[type.id] > 0)
      .sort((a, b) => typeCounts[b.id] - typeCounts[a.id]);
    const shownTypes = leadingTypes.slice(0, 2);
    const unknown = leadingTypes.find(type => type.id === unclassifiedType.id);
    if (unknown && !shownTypes.includes(unknown)) shownTypes.push(unknown);
    return h("article", { class: `collection-row${included ? " collection-row-included" : ""}`,
      "data-collection": id,
      "aria-labelledby": `collection-name-${id}`
    },
      h("div", { class: "collection-identity" },
        h("h2", { id: `collection-name-${id}` }, keyedButton(`selection-${id}`, row.name, () => {
          change(() => {
            if (included) {
              if (types) candidateTypes.set(id, types);
              delete draft.collections[id];
            } else {
              exact = state?.index ?? exact;
              draft.connection ??= { kind: "type", role: null, from: null, to: null };
              draft.collections[id] = types;
            }
          });
        }, { class: "collection-add", "aria-pressed": String(included) })),
        row.institution && row.institution !== row.name && h("p", { class: "collection-muted", text: row.institution })),
      h("div", { class: "collection-summary" },
      h("div", { class: "collection-object-count num", "aria-label": countLabel, role: "group" },
        h("span", { "aria-hidden": "true", text: shownCount }),
        sampled && h("span", { class: "collection-open-coverage", "aria-hidden": "true",
          text: types && count != null ? `${num(row.count)} sampled from ${num(row.fullOpenRecords)} OPEN objects` : `of ${num(row.fullOpenRecords)} OPEN` }),
        fullTyped && count != null && h("span", { class: "collection-open-coverage", "aria-hidden": "true",
          text: `of ${num(row.fullOpenRecords)} OPEN` })),
      shownTypes.length > 0 && h("ul", { class: "collection-leading-types", role: "list" },
        shownTypes.map(type => h("li", { text: `${type.label} ${num(typeCounts[type.id])}` })))),
      h("div", { class: "collection-selection" },
        keyedButton(`profile-${id}`, "Details", () => inspect(id),
          { "aria-label": `Details for ${row.name}`, "aria-haspopup": "dialog" })));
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
        selectedNames.length <= 2 ? h("strong", { text: selectionLabel }) :
          h("details", { open: openPanels.has("selection-names"), ontoggle: e => {
            if (!e.currentTarget.isConnected) return;
            if (e.currentTarget.open) openPanels.add("selection-names");
            else openPanels.delete("selection-names");
          } }, h("summary", { text: selectionLabel, "data-key": "selection-names" }), h("ul", { role: "list" },
            selectedNames.map(name => h("li", { text: name }))))),
      h("p", { "aria-live": "polite", text: valid ? count
        : error ?? (currentResult ? explanation(currentResult.reason) : hasWork() ? "Checking selection…" : "Choose a collection to open.") }),
      valid && shared && keyedButton("keys-all", "Shared keys", () => inspect("all"), { "aria-haspopup": "dialog" }),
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
          openPanels.clear();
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
    const focus = body.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    const result = resultForAll();
    const headline = h("header", { class: "collection-head" },
      h("h1", { text: "Collections" }));
    const catalogue = h("section", { class: "collection-catalog", "aria-label": "Collection catalogue" },
      h("div", { class: "collection-grid" }, rows.map(row => drawRow(row, result))));
    body.replaceChildren(...[headline,
      rows.length ? catalogue : h("p", { text: "This data release has no collections." }),
      hasWork() && setupConnection(),
      footer(result)].filter(Boolean));
    restoreFocus(body, focus);
    drawInspection();
  }

  refresh();
  return () => {
    revision++;
    if (fieldDialog.open) fieldDialog.close();
    if (inspectionDialog.open) inspectionDialog.close();
  };
}
