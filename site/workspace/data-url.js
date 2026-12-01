// Deployment configuration belongs to the HTML release, so shared links always use its catalogue.
const configuredRoot = globalThis.document?.querySelector('meta[name="workspace-data-root"]')?.content.trim();

export function workspaceDataUrl(path) {
  if (!configuredRoot) return "data/" + path;
  const root = new URL(configuredRoot.replace(/\/?$/, "/"), document.baseURI);
  return new URL(path, root).href;
}
