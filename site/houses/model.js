/**
 * What the figure shows: the column in which a house stands and its place there.
 *
 * One square is one house, whatever its size. Columns run from less to more, left to right.
 */
export const QUESTIONS = ["what", "who", "where", "when"];
/** What can be asked, with the questions an object has to answer for it at once. */
export const ASKS = { what: [0], who: [1], where: [2], when: [3], "where-when": [2, 3] };
export const CHECKS = ["there", "form", "meaning", "link", "becomes"];
export const FILLED = 0;
/**
 * No field of Kulturpool says what a place stands for (analysis/house_where.py), so for the place a
 * column of houses with a field of its own would be empty by definition and say nothing about them.
 */
export const NO_FIELD = new Set(["where"]);
const HALF = 0.5;
const NEARLY_ALL = 0.95;

export const sumOf = (list) => list.reduce((sum, n) => sum + n, 0);

/** Records of a house that answer every asked question at once. */
export function joint(house, asked) {
  const wanted = sumOf(asked.map((i) => 1 << i));
  return sumOf(house.combos.filter((_, mask) => (mask & wanted) === wanted));
}

export const share = (house, asked) => joint(house, asked) / house.n;

/** None, less than half, half or more, nearly all. */
export function step(part) {
  if (part === 0) return 0;
  if (part < HALF) return 1;
  return part < NEARLY_ALL ? 2 : 3;
}

export const largest = (counts) => counts.indexOf(Math.max(...counts));

/** Name the columns of a view and the column of one house. `part` gives the usable share of a house. */
export function columnsOf({ asked, check }, formCount, part) {
  if (check === "becomes") return { keys: [0, 1, 2, 3].map((n) => `usable.${n}`), at: (house) => step(part(house)) };
  if (check === "there") return { keys: [0, 1, 2, 3].map((n) => `steps.${n}`), at: (house) => step(share(house, asked)) };
  const answer = (house) => house.answers[QUESTIONS[asked[0]]];
  const without = (at) => (house) => (answer(house).states[FILLED] ? at(answer(house)) + 1 : 0);
  if (check === "link") return { keys: ["none", "link.0", "link.1", "link.2"], at: without((a) => (a.linked === a.states[FILLED] ? 2 : Math.min(a.linked, 1))) };
  // The most specific form stands on the right, so the order of the data is reversed.
  const last = check === "form" ? formCount - 1 : 2;
  const first = check === "meaning" && NO_FIELD.has(QUESTIONS[asked[0]]) ? 1 : 0;
  return {
    keys: ["none", ...Array.from({ length: last + 1 - first }, (_, k) => `${check}.${last - k}`)],
    at: without((a) => last - largest(check === "form" ? a.forms : a.meanings)),
  };
}

/**
 * Forms are kinds and no steps. One that is the most frequent form of no house gets no column, because
 * a column of 0 houses reads as a finding about the houses.
 */
export function withoutEmpty({ keys, at }, houses) {
  const used = [...new Set(houses.map(at))].sort((a, b) => a - b);
  return { keys: used.map((c) => keys[c]), at: (house) => used.indexOf(at(house)) };
}

/** Inside a column the larger house stands first and lowest. */
export const bySize = (houses) => houses.toSorted((a, b) => b.n - a.n);

/**
 * The largest square that lets every column hold its houses, and the place of each house.
 * All columns are equally wide, so the height of a column is the number of its houses.
 */
export function layout(houses, columns, width, height, most) {
  const narrow = width < 560;
  const gap = narrow ? 2 : 3;
  const between = narrow ? 6 : 24;
  const members = columns.keys.map(() => []);
  for (const house of houses) members[columns.at(house)].push(house);
  const own = (width - between * (members.length - 1)) / members.length;
  const rowOf = (size) => Math.max(1, Math.floor((own + gap) / (size + gap)));
  const highest = Math.max(...members.map((list) => list.length));
  let size = most;
  while (size > 6 && Math.ceil(highest / rowOf(size)) * (size + gap) - gap > height) size -= 1;
  const row = rowOf(size);
  const places = new Map();
  members.forEach((list, c) => {
    list.forEach((house, k) => {
      const x = c * (own + between) + (k % row) * (size + gap);
      const y = height - size - Math.floor(k / row) * (size + gap);
      places.set(house.id, { x, y });
    });
  });
  return { size, places, members, between };
}
