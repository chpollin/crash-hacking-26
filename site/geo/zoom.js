/**
 * Semantic zoom (ZOOM-01, site/DESIGN.md "Semantic zoom"): as the map window narrows, the unit
 * of a mark changes from country or region to city, district and street. A bin's place is
 * mapped to its display unit by walking the place and then `within` (enclosing places, nearest
 * first) from fine to coarse and taking the first place as coarse as the level or coarser.
 *
 * Unit keys: the place key for a regular unit; `in:<place>` for "irgendwo in <place>", a place
 * that is itself coarser than the level and so stays as its own unit, drawn as a grey ring.
 */

/** Levels by window width in degrees of longitude; `max` is the coarsest-allowed rank's bound. */
export const LEVELS = [
  { key: "land", label: "Land und Region", minWidth: 6, minRank: 0, maxRank: 1 },
  { key: "stadt", label: "Stadt", minWidth: 1.2, minRank: 2, maxRank: 2 },
  { key: "stadtteil", label: "Stadtteil", minWidth: 0.12, minRank: 3, maxRank: 3 },
  { key: "strasse", label: "Straße und Gebäude", minWidth: 0, minRank: 4, maxRank: 5 },
];
/** Shown instead of the level once the window holds few enough records to draw each one. */
export const RECORD_LEVEL = { key: "datensatz", label: "Datensätze" };
/** At most this many records in the window, and the map draws single records. */
export const RECORD_MAX = 300;

/** Coarse to fine; an unknown granularity counts as a settlement. */
const RANK = { country: 0, region: 1, settlement: 2, district: 3, street: 4, building: 5, address: 5 };
export const rankOf = (place) => RANK[place?.granularity] ?? 2;

/** Index into LEVELS for a window [lon0, lat0, lon1, lat1]. */
export function levelOf(win) {
  const w = win[2] - win[0];
  const i = LEVELS.findIndex((l) => w > l.minWidth);
  return i < 0 ? LEVELS.length - 1 : i;
}

/**
 * A mapper from place key to display unit at one level, memoised per place.
 * @returns {(placeKey: string) => {key: string, place: string, somewhere: boolean}}
 */
export function unitMapper(places, level) {
  const L = LEVELS[level];
  const memo = new Map();
  return (key) => {
    let u = memo.get(key);
    if (u) return u;
    const own = places[key];
    if (rankOf(own) < L.minRank) {
      // Coarser than the level: never moved into a district or street it may not lie in.
      u = { key: `in:${key}`, place: key, somewhere: true };
    } else {
      const chain = [key, ...(Array.isArray(own?.within) ? own.within : [])].filter((k) => Object.hasOwn(places, k));
      const hit = chain.find((k) => rankOf(places[k]) <= L.maxRank);
      // The chain ends finer than the level: its coarsest known place stands in.
      const place = hit ?? chain[chain.length - 1] ?? key;
      u = { key: place, place, somewhere: false };
    }
    memo.set(key, u);
    return u;
  };
}

/** The place key of a unit key. */
export const unitPlace = (unitKey) => String(unitKey ?? "").replace(/^in:/, "");
