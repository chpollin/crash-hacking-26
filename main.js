/** Load only the entry surface selected by the address. */
import { h, installTips } from "./shared/dom.js";
import { createModel } from "./shared/model.js";
import { configureOrigins, readState, rolesOf } from "./shared/state.js";
import { listViews, loadView, viewById } from "./shared/views.js";

const isStart = !location.search;
const head = document.querySelector(".site-head");
const app = document.getElementById("main");

function fail(message) {
  head.hidden = false;
  app.hidden = false;
  const notice = h("div", { class: "stage-note" },
    h("div", { class: "note-line" },
      h("p", { text: message, role: "alert" }),
      h("button", { type: "button", class: "text-btn", text: "Retry", onclick: () => location.reload() }),
    ),
  );
  document.getElementById("view").replaceChildren(notice);
}

async function readData() {
  const response = await fetch("data/bins.json");
  if (!response.ok) throw new Error(String(response.status));
  const data = await response.json();
  if (!data?.meta || !Array.isArray(data.meta.years) || data.meta.years.length !== 2
      || !Array.isArray(data.bins) || !data.places || typeof data.places !== "object") {
    throw new Error("Unexpected data shape");
  }
  data.bins = data.bins.filter(bin => Object.hasOwn(data.places, bin.place) && Array.isArray(bin.o));
  return data;
}

async function start() {
  installTips();
  head.hidden = isStart;
  app.hidden = isStart;
  const entry = isStart ? import("./shared/start.js") : import("./shared/app.js");
  // Data and the entry module load together. Check the module independently of the data request.
  entry.catch(() => {});
  const data = await readData().catch(() => null);
  if (!data) {
    fail("The records could not be loaded.");
    return;
  }

  configureOrigins(data.meta);
  const roles = rolesOf(data.meta);
  const model = createModel(data, roles);
  const domain = model.yearDomain();
  const views = listViews();
  const state = readState(data, { roles, years: domain, views: views.map(view => view.id) });
  const names = Object.values(data.meta.providers ?? {})
    .map(provider => provider.name).filter(Boolean).sort((a, b) => a.localeCompare(b, "en"));
  for (const element of document.querySelectorAll(".js-providers")) {
    element.textContent = names.join(", ") || "None listed";
  }

  try {
    if (isStart) {
      const { renderStart } = await entry;
      const skip = document.querySelector(".skip");
      skip.href = "#start";
      skip.textContent = "Skip to content";
      renderStart(model, views, state);
    } else {
      // Start loading the active view while the workbench module is still in flight.
      loadView(viewById(state.view) ?? views[0]).catch(() => {});
      const { startWorkbench } = await entry;
      startWorkbench({ data, model, domain, state });
    }
  } catch {
    fail("The page could not be loaded.");
  }
}

start();
