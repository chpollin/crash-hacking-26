import { h, num, safeUrl } from "../shared/dom.js";
import { charlemagneCube } from "./charlemagne-cube.js";
import { institutionWebsites } from "./institution-websites.js";

const repository = "https://github.com/chpollin/crash-hacking-26";
const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });
const link = (href, text) => h("a", { href, text });

function dataRelease(catalog, institutionCount) {
  const scope = catalog.testData ? "Test data"
    : catalog.coverageScope === "full-open" ? "Full export of records with open aggregation rights"
    : catalog.coverageScope === "open-sample" ? "Sample of records with open aggregation rights" : "Catalogue export";
  const count = catalog.collections.reduce((total, collection) => total + collection.count, 0);
  const day = catalog.dataStand?.split("T")[0];
  const date = day && new Date(day);
  return h("p", { class: "ws-about-release" },
    h("strong", { text: scope + "." }),
    h("span", { text: `${num(count)} records from ${num(institutionCount)} holding institutions.` }),
    date && Number.isFinite(date.getTime()) && [" Data as of ", h("time", { datetime: day, text: dateFormat.format(date) }), "."]);
}

function contributingInstitutions(catalog) {
  const byName = new Map();
  for (const collection of catalog.collections) {
    const name = collection.institution || collection.name;
    const href = safeUrl(institutionWebsites.get(collection.id));
    if (name && (!byName.has(name) || href)) byName.set(name, href);
  }
  return [...byName].sort(([a], [b]) => a.localeCompare(b, "en"));
}

export function renderAbout(container, catalog) {
  const institutions = contributingInstitutions(catalog);
  const entries = institutions.map(([name, href]) => h("li", {}, href ? link(href, name) : name));
  container.append(h("article", { class: "ws-about", "aria-labelledby": "workspace-about-title" },
    h("header", { class: "ws-about-intro" },
      h("div", { class: "ws-about-opening" },
        h("h2", { id: "workspace-about-title" }, "Space Time ", h("br"), "Kultur(pool)Cube"),
        h("p", { class: "ws-about-lede", text: "Search Kulturpool’s museum and archive catalogues for objects, then follow their recorded places and dates." }),
        h("p", { class: "ws-about-event" }, "Developed at ",
          link("https://crash-this.github.io/", "CRASH 2026"),
          ", the Cultural Heritage Advanced Search Hackathon in Graz, 30 November–1 December 2026.")),
      charlemagneCube()),
    h("div", { class: "ws-about-overview" },
      h("section", { "aria-labelledby": "about-method" },
        h("h3", { id: "about-method", text: "How it was made" }),
        h("p", { text: "A human operator directed frontier AI agents in Claude Code and Codex to analyse the records, build the prototype and test it." }),
        h("p", { text: "For the Trust track, we kept original catalogue wording and showed sources and rights on each object card. AI-generated claims remain proposals until a person confirms them." }),
        h("p", { class: "ws-about-docs" }, link(repository + "#readme", "Project README"),
          link(repository + "/tree/main/knowledge", "Method documentation"))),
      h("section", { "aria-labelledby": "about-data" },
        h("h3", { id: "about-data", text: "Data and rights" }),
        dataRelease(catalog, institutions.length),
        h("p", {}, link("https://kulturpool.at/", "Kulturpool"),
          " aggregates the institutions’ catalogue metadata and distributes it under ",
          link("https://creativecommons.org/publicdomain/zero/1.0/", "CC0 1.0"), ". Image rights are recorded per object."),
        h("p", { class: "ws-about-docs" }, link("https://kulturpool.at/en/content/usage-rights", "Kulturpool usage rights")))),
    institutions.length > 0 && h("section", { "aria-labelledby": "about-institutions" },
      h("h3", { id: "about-institutions", text: "Holding institutions" }),
      h("ul", { class: "ws-about-institutions", role: "list" }, entries)),
    h("section", { class: "ws-about-credits", "aria-labelledby": "about-credits" },
      h("h3", { id: "about-credits", text: "Infrastructure and sources" }),
      h("p", {}, "The computational results have been achieved using the Digital Humanities Infrastructure Austria (",
        link("https://www.dhinfra.at/gpu-cluster/", "DHinfra.at"), ")."),
      h("p", {}, "Atzenhofer-Baumgartner, Florian, David Fleischhacker, Max Resch, Lukas Waldhofer and Michael Otto (2026). ",
        h("cite", {}, link("https://doi.org/10.48550/arXiv.2609.10552",
          "Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at")),
        ". arXiv:2609.10552."),
      h("p", {}, "The overview basemap uses public-domain data from ",
        link("https://www.naturalearthdata.com/about/terms-of-use/", "Natural Earth"), "."))));
}
