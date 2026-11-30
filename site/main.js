import { loadCatalog } from "./workspace/data.js";
import { canUseLegacyFallback, migrateTimeRoute, usesLegacyRoute } from "./workspace/routes.js";

async function startLegacy() {
  const migrated = migrateTimeRoute(location.search);
  if (migrated) history.replaceState(null, "", migrated + location.hash);
  const template = document.getElementById("legacy-template");
  document.getElementById("workspace").remove();
  template.replaceWith(template.content);
  const { startLegacy } = await import("./legacy.js");
  startLegacy();
}

async function start() {
  if (usesLegacyRoute(location.search)) {
    await startLegacy();
    return;
  }
  const { startWorkspace, showStartupError } = await import("./workspace/app.js");
  try {
    const catalog = await loadCatalog();
    startWorkspace(catalog);
  } catch (error) {
    if (error.status === 404 && canUseLegacyFallback(location.search)) await startLegacy();
    else showStartupError(() => location.reload());
  }
}

start();
