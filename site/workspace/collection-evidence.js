import { h, num, safeUrl } from "../shared/dom.js";
import { dateRoles, personRoles, placeRoles, roleLabel } from "./labels.js";
import { collectionPart } from "./selection.js";
import { countOf, keyedButton, restoreFocus } from "./collection-controls.js";

const connectionRoles = { person: personRoles, place: placeRoles, period: dateRoles };
const PAGE_SIZE = 12;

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

export function createCollectionEvidence({ inspectionDialog, catalog, names, labels, loadIndex, lookup, loadDetail, typesFor }) {
  const fieldDialog = h("dialog", { class: "collection-dialog", "aria-labelledby": "collection-dialog-title" });

  let evidenceOrigin;
  function closeEvidence() {
    fieldDialog.close();
    if (inspectionDialog.open) restoreFocus(inspectionDialog, evidenceOrigin);
  }

  fieldDialog.addEventListener("cancel", event => {
    event.preventDefault();
    closeEvidence();
  });

  function detailsDialog(title, source) {
    evidenceOrigin = document.activeElement?.dataset.key;
    fieldDialog.replaceChildren(h("h2", { id: "collection-dialog-title", text: title }), source,
      keyedButton("collection-dialog-close", "Close", closeEvidence, { autofocus: true }));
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

  function showKey(descriptor, loaded, kind) {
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
            evidence.map(claim => h("p", { text: evidenceText(claim, catalog, kind) })),
            keyedButton(`source-${id}`, "Show object source", getSource), source));
        }
      }
      content.append(h("section", {}, h("h3", { text: `${names.get(cid)} (${num(count)})` }),
        !(objects instanceof Map) && h("p", { class: "collection-muted", text: "Examples from the source records" }), list, more));
      nextPage();
    }
    detailsDialog(labels.get(descriptor.id) ?? descriptor.label, content);
  }

  return { dialog: fieldDialog, showField, showKey };
}
