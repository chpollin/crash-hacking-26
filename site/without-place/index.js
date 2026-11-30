/**
 * The Without place view: a provider × time matrix for the
 * chosen part of the composition (default: every record without a place; "Place only" adds the list
 * of its places). It registers through the plug-in API (../shared/views.js) like the
 * geographic views and draws only from model.compute's `matrix`.
 */
import { h } from "../shared/dom.js";
import { createMatrix } from "../shared/matrix.js";
import { registerView } from "../shared/views.js";

let matrix = null;
let element = null;

registerView({
  id: "ohne-ort",
  label: "Without place",
  mount(container, { store }) {
    matrix ??= createMatrix((teil) => store.set({ teil }));
    element ??= h("div", { class: "noplace-view" }, matrix.element);
    container.replaceChildren(element);
  },
  unmount: () => element?.remove(),
  update: (state, v) => matrix?.update(v.matrix, state),
  focusTarget: () => element?.querySelector("canvas") ?? null,
});
