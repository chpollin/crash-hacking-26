import { h, icon, num, updateTip } from "../shared/dom.js";

/** Identical save/remove interaction for one catalogue object or an exact-ID group. */
export function bookmarkButton({ ids, basket, mark, unmark, title, attributes = {}, onChange }) {
  const keys = [...new Set(ids)];
  const control = h("button", { ...attributes, type: "button", "data-tip-align": "end",
    onclick() {
      const save = !keys.every(id => basket.has(id));
      if (save) mark(keys);
      else unmark(keys);
      refresh();
      onChange?.(save);
    },
  }, icon("bookmark", 18));
  control.classList.add("ws-bookmark");
  function refresh() {
    const savedCount = keys.filter(id => basket.has(id)).length;
    const saved = savedCount === keys.length;
    const changed = saved ? savedCount : keys.length - savedCount;
    const quantity = keys.length > 1 ? ` ${num(changed)} ${changed === 1 ? "object" : "objects"}` : "";
    const label = saved ? `Remove${quantity} from basket` : `Save${quantity} to basket`;
    control.disabled = !keys.length;
    control.setAttribute("aria-pressed", saved ? "true" : savedCount ? "mixed" : "false");
    control.setAttribute("aria-label", title ? `${label}: ${title}` : label);
    control.dataset.tip = label;
    updateTip(control);
  }
  refresh();
  return control;
}
