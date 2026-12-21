import { bucketYears, EARLY, NB } from "./timescale.js";
import { h, num } from "./dom.js";

export function attachInspector(plot, canvas, layout) {
  const reading = h("span", { class: "band-reading", hidden: true, "aria-hidden": "true" });
  plot.append(reading);
  canvas.removeAttribute("aria-hidden");
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "slider");
  canvas.setAttribute("aria-label", "Inspect decade counts before the time filter");
  canvas.setAttribute("aria-valuemin", "0");
  canvas.setAttribute("aria-valuemax", String(NB - 1));
  let data;
  let index = 0;
  function show(visible) {
    const [start, end] = bucketYears(index);
    const period = start === null ? `Before ${EARLY}` : `${start}–${end}`;
    const placed = data.placed[index].reduce((a, b) => a + b, 0);
    const counts = `${num(placed)} with place, ${num(data.unplaced[index])} without place`;
    reading.textContent = `${period}, ${data.approx ? "about " : ""}${counts}`;
    canvas.setAttribute("aria-valuenow", String(index));
    canvas.setAttribute("aria-valuetext", reading.textContent);
    reading.hidden = !visible;
  }
  canvas.addEventListener("pointermove", event => {
    const scale = layout();
    const x = event.clientX - canvas.getBoundingClientRect().left;
    if (!scale || x < scale.x0 || x >= scale.x1) return show(false);
    index = data.placed.findLastIndex((_, i) => x >= scale.bx(i));
    show(true);
  });
  canvas.addEventListener("pointerleave", () => show(document.activeElement === canvas));
  canvas.addEventListener("focus", () => show(true));
  canvas.addEventListener("blur", () => show(false));
  canvas.addEventListener("keydown", event => {
    const steps = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1,
      PageUp: 10, PageDown: -10, Home: -NB, End: NB };
    if (!Object.hasOwn(steps, event.key)) return;
    event.preventDefault();
    index = Math.min(NB - 1, Math.max(0, index + steps[event.key]));
    show(true);
  });
  return next => {
    data = next;
    show(document.activeElement === canvas);
  };
}
