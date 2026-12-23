import { h } from "../shared/dom.js";
import { bookmarkButton } from "./bookmark.js";
import { imagePlaceholder } from "./record-detail.js";

export async function pictureCollection({ repository, basket, signal, updateBasket }) {
  const response = await fetch(new URL("./charlemagne-works.json", import.meta.url), { signal });
  if (!response.ok) throw new Error("The picture selection could not be loaded.");
  const works = await response.json();
  const records = await repository.lookup(works.map(work => work.id));
  const available = new Set(records.map(record => record.id));
  const collections = new Map();
  for (const work of works) {
    if (!available.has(work.id)) continue;
    if (!collections.has(work.museum)) collections.set(work.museum, []);
    collections.get(work.museum).push(work);
  }
  const gallery = h("section", { class: "ws-picture-gallery" },
    h("h2", { text: "Collect pictures of Charlemagne" }),
    h("p", {}, available.size ? "Bookmark pictures to collect them across institutions. " : "No pictures from this selection are available in this catalogue. ",
      h("a", { href: "?view=explore&mode=basket&scope=collections", text: "Open saved objects" })));
  for (const [museum, pictures] of collections) {
    gallery.append(h("section", {}, h("h3", { text: museum }), h("ul", {}, pictures.map(work => {
      const save = bookmarkButton({ ids: [work.id], title: work.title, basket,
        mark: ids => updateBasket(ids, true), unmark: ids => updateBasket(ids, false) });
      return h("li", {}, h("img", { src: work.thumbnail, alt: work.title, loading: "lazy",
        onerror: event => event.currentTarget.replaceWith(imagePlaceholder()) }),
        h("div", { class: "ws-picture-title" }, h("a", { href: work.source, text: work.title }), save),
        h("small", {}, [work.date, work.credit !== museum && work.credit].filter(Boolean).join(", "),
          " ", h("a", { href: work.rights, text: work.rights.includes("/zero/") ? "CC0" : "Public Domain Mark" })));
    }))));
  }
  return gallery;
}
