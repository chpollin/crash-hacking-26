import { h, num, safeUrl } from "../shared/dom.js";
import { dateRoles, personRoles, placeRoles, roleLabel } from "./labels.js";
import { keyedButton, restoreFocus } from "./collection-controls.js";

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

export function createCollectionEvidence({ root, catalog, names, labels, lookup, loadDetail }) {
  let active;
  const trigger = key => [...root.querySelectorAll("button[data-key]")].find(node => node.dataset.key === key);
  const expanded = key => String(active?.opener === key);
  const anchor = (id) => h("div", { id }, active?.host === id && active.panel);

  function clear({ focus = false, host } = {}) {
    if (!active || (host && active.host !== host)) return;
    const { opener, panel } = active;
    active = null;
    trigger(opener)?.setAttribute("aria-expanded", "false");
    panel.remove();
    if (focus) restoreFocus(root, opener);
  }

  function show(host, opener, title, source) {
    const wasOpen = active?.opener === opener;
    clear({ focus: wasOpen });
    if (wasOpen) return false;
    const entry = root.ownerDocument.getElementById(host);
    if (!entry || !root.contains(entry)) return false;
    const close = () => clear({ focus: true });
    const heading = h("h4", { id: "collection-evidence-title", tabindex: -1,
      "data-key": "collection-evidence-title", text: title });
    const panel = h("section", { class: "collection-inline-evidence", "aria-labelledby": heading.id,
      onkeydown: event => {
        if (event.key !== "Escape") return;
        event.stopPropagation();
        close();
      } },
      h("div", { class: "collection-evidence-heading" }, heading, keyedButton("collection-evidence-close", "Close", close)),
      source);
    active = { host, opener, panel };
    entry.append(panel);
    trigger(opener)?.setAttribute("aria-expanded", "true");
    heading.focus();
    return true;
  }

  function objectSource(detail, title) {
    const href = safeUrl(detail?.sourceUrl ?? detail?.kulturpoolUrl ?? detail?.source ?? detail?.url);
    return href ? h("a", { href, text: detail.title ?? title }) : h("span", { text: title });
  }

  function showKey(host, opener, descriptor, loaded, kind) {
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
    show(host, opener, labels.get(descriptor.id) ?? descriptor.label, content);
  }

  return { anchor, clear, expanded, showKey };
}
