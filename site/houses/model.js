/**
 * What the figure shows: the parts of one square and the column in which a house stands.
 *
 * One square is one house and all its objects. A filled height is always a share of these
 * objects, on every level of the view. Columns run from less to more, left to right.
 */
export const QUESTIONS = ["what", "who", "where", "when"];
export const CHECKS = ["there", "form", "meaning", "link"];
export const FILLED = 0;
const UNKNOWN = 1;
const ASIDE = 2;
const HALF = 0.5;

export const sumOf = (list) => list.reduce((sum, n) => sum + n, 0);
const add = (a, b) => a.map((n, i) => n + b[i]);

/** Records of a house that answer every asked question at once. */
export function joint(house, asked) {
  const wanted = sumOf(asked.map((i) => 1 << i));
  return sumOf(house.combos.filter((_, mask) => (mask & wanted) === wanted));
}

export const share = (house, asked) => joint(house, asked) / house.n;

/** All houses added up, in the shape of one house. */
export function together(houses, ranges) {
  const answers = {};
  for (const key of QUESTIONS) {
    const rows = houses.map((house) => house.answers[key]);
    const meanings = rows.filter((row) => row.meanings).map((row) => row.meanings);
    answers[key] = {
      states: rows.map((row) => row.states).reduce(add),
      forms: rows.map((row) => row.forms).reduce(add),
      meanings: meanings.length ? meanings.reduce(add) : null,
      linked: sumOf(rows.map((row) => row.linked)),
      fields: [],
      top: [],
      examples: [],
    };
  }
  if (ranges) answers.when.ranges = ranges;
  return { id: "", n: sumOf(houses.map((house) => house.n)), combos: houses.map((house) => house.combos).reduce(add), answers };
}

const hue = (i) => `var(--ask-${QUESTIONS[i]})`;
const mix = (i, part) => `color-mix(in oklab, ${hue(i)} ${part}%, var(--ground))`;
/** Steps of one hue, the most specific first and darkest. */
const RAMPS = {
  3: (i) => [`color-mix(in oklab, ${hue(i)}, var(--ink) 40%)`, mix(i, 80), mix(i, 34)],
  5: (i) => [`color-mix(in oklab, ${hue(i)}, var(--ink) 48%)`, hue(i), mix(i, 68), mix(i, 44), mix(i, 22)],
};
export const ramp = (i, steps) => RAMPS[steps > 3 ? 5 : 3](i);
export const solid = hue;
export const pale = (i) => mix(i, 26);

const stack = (parts) => {
  let from = 0;
  return parts.map(([key, height, fill]) => {
    const part = { key, x: 0, w: 1, from, height, fill };
    from += height;
    return part;
  });
};

/** The filled parts of a square in shares of its side. `from` counts from the bottom. */
export function partsOf(house, { asked, check }) {
  if (asked.length === 1 && check) {
    const i = asked[0];
    const answer = house.answers[QUESTIONS[i]];
    const of = (n) => n / house.n;
    if (check === "form") return stack(answer.forms.map((n, k) => [`s${k}`, of(n), ramp(i, 5)[k]]));
    if (check === "meaning") return stack((answer.meanings ?? []).map((n, k) => [`s${k}`, of(n), ramp(i, 3)[k]]));
    if (check === "link") {
      return stack([["s0", of(answer.linked), ramp(i, 3)[0]], ["s1", of(answer.states[FILLED] - answer.linked), pale(i)]]);
    }
    return stack([
      [`c${i}`, of(answer.states[FILLED]), hue(i)],
      ["s3", of(answer.states[UNKNOWN]), "url(#unknown)"],
      ["s4", of(answer.states[ASIDE]), "url(#aside)"],
    ]);
  }
  const shown = asked.length ? asked : [0, 1, 2, 3];
  const both = asked.length > 1 ? share(house, asked) : null;
  return shown.flatMap((i, at) => {
    const own = share(house, [i]);
    const place = { x: at / shown.length, w: 1 / shown.length };
    if (both === null) return [{ key: `c${i}`, ...place, from: 0, height: own, fill: hue(i) }];
    return [
      { key: `c${i}`, ...place, from: 0, height: both, fill: hue(i) },
      { key: `p${i}`, ...place, from: both, height: own - both, fill: pale(i) },
    ];
  });
}

/** None, up to a quarter, up to half, up to three quarters, more, all. */
function step(part) {
  if (part === 0) return 0;
  return part === 1 ? 5 : Math.min(4, Math.ceil(part * 4));
}

const largest = (counts) => counts.indexOf(Math.max(...counts));

/** Name the columns of a view and the column of one house. */
export function columnsOf({ asked, check }, formCount, houses) {
  if (!asked.length) {
    const answered = (house) => QUESTIONS.filter((_, i) => share(house, [i]) >= HALF).length;
    // "0 houses" beside a share of objects reads as a contradiction, so an empty first column is left out.
    const first = houses.some((house) => !answered(house)) ? 0 : 1;
    return { keys: [0, 1, 2, 3, 4].slice(first).map((n) => `answers.${n}`), at: (house) => answered(house) - first, first };
  }
  const steps = [0, 1, 2, 3, 4, 5].map((n) => `steps.${n}`);
  if (asked.length > 1 || check === "there") return { keys: steps, at: (house) => step(share(house, asked)) };
  const answer = (house) => house.answers[QUESTIONS[asked[0]]];
  const without = (at) => (house) => (answer(house).states[FILLED] ? at(answer(house)) + 1 : 0);
  if (check === "link") return { keys: ["none", "link.0", "link.1", "link.2"], at: without((a) => (a.linked === a.states[FILLED] ? 2 : Math.min(a.linked, 1))) };
  // The most specific form stands on the right, so the order of the data is reversed.
  const last = check === "form" ? formCount - 1 : 2;
  return {
    keys: ["none", ...Array.from({ length: last + 1 }, (_, k) => `${check}.${last - k}`)],
    at: without((a) => last - largest(check === "form" ? a.forms : a.meanings)),
  };
}

/**
 * The share of all objects to which the name of each column applies, for instance the objects
 * whose date is a year. Null where a column names a group of houses and no kind of object.
 */
export function objectShares(all, { asked, check }, formCount) {
  const part = (n) => n / all.n;
  if (!asked.length) {
    const bits = (mask) => QUESTIONS.filter((_, i) => mask & (1 << i)).length;
    return [0, 1, 2, 3, 4].map((n) => part(sumOf(all.combos.filter((_, mask) => bits(mask) === n))));
  }
  if (check !== "form" && check !== "meaning") return null;
  const answer = all.answers[QUESTIONS[asked[0]]];
  const parts = check === "form" ? answer.forms.slice(0, formCount) : answer.meanings;
  return [all.n - answer.states[FILLED], ...parts.toReversed()].map(part);
}

/** Which questions most objects answer, as a number, so that houses with one pattern stand together. */
const pattern = (house) => sumOf(QUESTIONS.map((_, i) => (share(house, [i]) >= HALF ? 1 << (3 - i) : 0)));

/** Order inside a column: by pattern in the first picture, by the asked share in the others. */
export function ordered(houses, { asked }) {
  const value = asked.length ? (house) => Math.round(share(house, asked) * 20) : pattern;
  return houses.map((house) => [value(house), house]).sort((a, b) => b[0] - a[0] || b[1].n - a[1].n).map(([, house]) => house);
}

/**
 * The largest square that lets every column hold its houses, and the place of each house.
 * A column widens with the root of its houses, so it grows in both directions and the
 * filled area stays the number of houses. No column is narrower than its label.
 */
export function layout(houses, columns, width, height, most) {
  const narrow = width < 560;
  const gap = narrow ? 2 : 4;
  const between = narrow ? 4 : 24;
  const members = columns.keys.map(() => []);
  for (const house of houses) members[columns.at(house)].push(house);
  const least = narrow ? 51 : 92;
  const free = width - between * (members.length - 1) - least * members.length;
  const roots = members.map((list) => Math.sqrt(list.length));
  const widths = roots.map((root) => least + (free * root) / (sumOf(roots) || 1));
  const rowOf = (size, c) => Math.max(1, Math.floor((widths[c] + gap) / (size + gap)));
  const tooHigh = (size) => members.some((list, c) => Math.ceil(list.length / rowOf(size, c)) * (size + gap) - gap > height);
  let size = most;
  while (size > 6 && tooHigh(size)) size -= 1;
  const places = new Map();
  let left = 0;
  members.forEach((list, c) => {
    list.forEach((house, k) => {
      const x = left + (k % rowOf(size, c)) * (size + gap);
      const y = height - size - Math.floor(k / rowOf(size, c)) * (size + gap);
      places.set(house.id, { x, y });
    });
    left += widths[c] + between;
  });
  return { size, places, members, widths, between };
}
