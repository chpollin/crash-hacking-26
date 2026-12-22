import { homeCubeHref } from "./presentation-examples.js";
import { h, num } from "../shared/dom.js";
import { charlemagneCube } from "./charlemagne-cube.js";

const repository = "https://github.com/chpollin/crash-hacking-26";
const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });
const link = (href, text) => h("a", { href, text });

function dataRelease(catalog, institutionCount) {
  const scope = catalog.testData ? "Test data"
    : catalog.coverageScope === "full-open" ? "All catalogue records marked CC0 or Public Domain Mark by Kulturpool"
    : catalog.coverageScope === "open-sample" ? "Sample of catalogue records marked CC0 or Public Domain Mark by Kulturpool" : "Catalogue export";
  const count = catalog.collections.reduce((total, collection) => total + collection.count, 0);
  const day = catalog.dataStand?.split("T")[0];
  const date = day && new Date(day);
  return h("p", { class: "ws-about-release" },
    h("strong", { text: scope + "." }),
    h("span", { text: `${num(count)} records from ${num(institutionCount)} holding institutions.` }),
    date && Number.isFinite(date.getTime()) && [" Data as of ", h("time", { datetime: day, text: dateFormat.format(date) }), "."]);
}

function hackathonCredit() {
  return h("p", { class: "ws-about-event" }, "Developed at ",
    link("https://crash-this.github.io/", "CRASH 2026"),
    ", the Cultural Heritage Advanced Search Hackathon in Graz, 30 November–1 December 2026.");
}

function renderHomeIntro(container, browse, cubeHref, compare) {
  const { figure } = charlemagneCube();
  container.append(h("header", { class: "ws-home-intro" },
    h("div", { class: "ws-about-opening" },
      h("h2", { id: "workspace-about-title" }, "Space Time ", h("a", { class: "brand-kulturpool", href: "https://kulturpool.at/" }, "(Kulturpool)"), " Cube"),
      h("p", { class: "ws-about-lede", text: "Search Kulturpool’s museum and archive catalogues, then follow the recorded places and dates." }),
      // A plain form, so the first action works before any search data is loaded.
      h("form", { class: "ws-home-search", role: "search" },
        h("input", { type: "hidden", name: "view", value: "explore" }),
        h("input", { type: "hidden", name: "scope", value: "search" }),
        h("input", { type: "search", name: "q", required: true, "aria-label": "Search objects", placeholder: "Graz, letter, Klimt" }),
        h("button", { type: "submit", text: "Search" })),
      h("p", { class: "ws-about-docs" }, cubeHref && link(cubeHref, "Open the space-time cube"), compare, browse)),
    figure));
}

function aboutOverview(catalog, institutionCount) {
  return h("div", { class: "ws-about-overview" },
      h("section", { "aria-labelledby": "about-method" },
        h("h2", { id: "about-method", text: "How it was made" }),
        hackathonCredit(),
        h("p", { text: "A human operator directed frontier AI agents in Claude Code and Codex to analyse the records, build the prototype and test it." }),
        h("p", { text: "The Institutions view was added after the hackathon. It counts how all institutions describe their objects, including those without an open licence, in the Kulturpool export of 8 December 2026." }),
        h("p", { text: "For the Trust track, we kept original catalogue wording and showed sources and rights on each object card. AI-generated claims remain proposals until a person confirms them." }),
        h("p", { class: "ws-about-docs" }, link(repository + "#readme", "Project README"),
          link(repository + "/tree/main/knowledge", "Method documentation"))),
      h("section", { "aria-labelledby": "about-data" },
        h("h2", { id: "about-data", text: "Data and rights" }),
        dataRelease(catalog, institutionCount),
        h("p", {}, link("https://kulturpool.at/", "Kulturpool"),
          " aggregates the institutions’ catalogue metadata and distributes it under ",
          link("https://creativecommons.org/publicdomain/zero/1.0/", "CC0 1.0"), ". Image rights are recorded per object."),
        h("p", { class: "ws-about-docs" }, link("https://kulturpool.at/en/content/usage-rights", "Kulturpool usage rights"))));
}

function aboutCredits() {
  return h("section", { class: "ws-about-credits", "aria-labelledby": "about-credits" },
      h("h2", { id: "about-credits", text: "Infrastructure and sources" }),
      h("p", {}, "The computational results have been achieved using the Digital Humanities Infrastructure Austria (",
        link("https://www.dhinfra.at/gpu-cluster/", "DHinfra.at"), ")."),
      h("p", {}, "Atzenhofer-Baumgartner, Florian, David Fleischhacker, Max Resch, Lukas Waldhofer and Michael Otto (2026). ",
        h("cite", {}, link("https://doi.org/10.48550/arXiv.2609.10552",
          "Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at")),
        ". arXiv:2609.10552."),
      h("p", {}, "The overview basemap uses public-domain data from ",
        link("https://www.naturalearthdata.com/about/terms-of-use/", "Natural Earth"), "."));
}

export function renderHome(container, catalog, browse, compare) {
  renderHomeIntro(container, browse, homeCubeHref(catalog), compare);
  const institutions = new Set(catalog.collections.map(({ institution, name }) => institution || name).filter(Boolean));
  container.append(h("footer", { class: "ws-home-footer" }, aboutOverview(catalog, institutions.size), aboutCredits()));
}
