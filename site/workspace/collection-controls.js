import { h, num } from "../shared/dom.js";

export const countOf = (count, label) => `${num(count)} ${label}${count === 1 ? "" : "s"}`;

export function keyedButton(key, label, action, attrs = {}) {
  return h("button", { type: "button", "data-key": key, onclick: action, ...attrs }, label);
}

export function selectControl(key, label, choices, value, action) {
  return h("label", {}, h("span", { text: label }),
    h("select", { "data-key": key, onchange: e => action(e.target.value) },
      choices.map(([id, name]) => h("option", { value: id, selected: id === value, text: name }))));
}

export function checkbox(key, label, checked, action) {
  return h("label", { class: "collection-check" },
    h("input", { type: "checkbox", checked, "data-key": key, onchange: e => action(e.target.checked) }), label);
}

export function restoreFocus(root, key) {
  const target = key ? [...root.querySelectorAll("[data-key]")].find(node => node.dataset.key === key) : null;
  target?.focus({ preventScroll: true });
  return Boolean(target);
}
