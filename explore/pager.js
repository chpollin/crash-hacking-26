import { h, num } from "../shared/dom.js";

export function createPager(size, onPage) {
  let page = 0;
  const previous = h("button", { type: "button", class: "text-btn", text: "Previous", onclick: () => move(-1) });
  const next = h("button", { type: "button", class: "text-btn", text: "Next", onclick: () => move(1) });
  const status = h("span", { "aria-live": "polite" });
  const element = h("nav", { class: "explore-pages", "aria-label": "Pages", hidden: true }, previous, status, next);

  function move(direction) {
    const active = document.activeElement;
    page += direction;
    onPage();
    if (active === previous && previous.disabled) next.focus();
    if (active === next && next.disabled) previous.focus();
  }

  return {
    element,
    reset() { page = 0; },
    showIndex(index) {
      if (index >= 0) page = Math.floor(index / size);
    },
    slice(items) {
      const pages = Math.max(1, Math.ceil(items.length / size));
      page = Math.min(page, pages - 1);
      element.hidden = pages === 1;
      previous.disabled = page === 0;
      next.disabled = page + 1 >= pages;
      const text = `Page ${num(page + 1)} of ${num(pages)}`;
      if (status.textContent !== text) status.textContent = text;
      return items.slice(page * size, (page + 1) * size);
    },
  };
}
