import { h } from "../shared/dom.js";
import { itinerary, regestUrl } from "./charlemagne.js";

const dates = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const days = iso => Date.parse(iso + "T00:00:00Z") / 86_400_000;
const dayLabel = day => dates.format(day * 86_400_000);
const scope = "Charlemagne’s journey to Rome";
const { stations, window, year, defaultStation } = itinerary;
const events = stations.map(station => ({
  ...station, key: station.id, label: station.place, placeId: station.place,
  start: days(station.from), end: days(station.to),
}));
const byPlace = new Map();
for (const event of events) {
  if (!byPlace.has(event.placeId)) byPlace.set(event.placeId, {
    key: event.placeId, placeId: event.placeId, label: event.place, lon: event.lon, lat: event.lat, events: [],
  });
  byPlace.get(event.placeId).events.push(event);
}

function relatedObject(object) {
  const url = new URL("../", import.meta.url);
  url.search = new URLSearchParams({ view: "explore", scope: "search", q: "Karl der Große", record: object.id });
  return h("div", {},
    h("strong", { text: "Later depiction" }),
    h("div", { class: "wg-single-preview" },
      h("img", { alt: object.title, lang: "de", width: 96, height: 96,
        src: new URL(`../assets/charlemagne/${object.id}.webp`, import.meta.url),
        onerror: event => event.currentTarget.parentElement.remove() })),
    h("p", {}, h("a", { href: url.href, lang: "de", text: object.title })),
    h("p", {}, `${object.institution}, ${object.date}, `,
      h("a", { href: object.rightsUrl, text: object.rights })));
}

export const charlemagneEventLayer = {
  scope, year, window, events, byPlace, defaultStation, dayLabel,
  domain: [days("0800-08-01"), days("0800-12-25")],
  ticks: ["0800-08-01", "0800-09-01", "0800-10-01", "0800-11-01", "0800-12-25"].map(days),
  journey: events.map(event => event.placeId).filter((place, i, stops) => i === 0 || place !== stops[i - 1]),
  detail(event) {
    return [
      h("p", { text: `${event.place}, ${event.date} ${year}` }),
      h("p", { text: event.summary }),
      event.dating && h("p", { class: "wg-source-summary", text: event.dating }),
      h("p", {}, h("a", { href: regestUrl(event.regest), text: `Source: RI I Nr. ${event.regest}` })),
      event.object && relatedObject(event.object),
    ];
  },
};
