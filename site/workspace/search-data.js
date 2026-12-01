import { intersectsTime, UNKNOWN_TYPE } from "./selection.js";

const repositories = new WeakMap();
const latestResults = new WeakMap();
const encoder = new TextEncoder();
const words = /[\p{L}\p{N}]+/gu;
const fieldLabels = ["Identifier", "Title", "Supplied name", "Subject", "Description"];
const collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function fold(value) {
  return String(value ?? "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/ß/g, "ss");
}

export function normalizeSearch(value) {
  return (fold(value).match(words) ?? []).join(" ");
}

export function searchBucket(term) {
  let hash = 0x811c9dc5;
  for (const byte of encoder.encode(term)) hash = Math.imul(hash ^ byte, 0x01000193);
  return (hash & 0xff).toString(16).padStart(2, "0");
}

async function mapLimited(items, task, signal) {
  let offset = 0;
  const results = new Array(items.length);
  async function worker() {
    while (offset < items.length) {
      signal?.throwIfAborted();
      const current = offset++;
      results[current] = await task(items[current]);
    }
  }
  await Promise.all(Array.from({ length: Math.min(6, items.length) }, worker));
  return results;
}

function repository(catalog) {
  if (!repositories.has(catalog)) repositories.set(catalog, { cache: new Map(), retries: new Set() });
  const { cache, retries } = repositories.get(catalog);
  return async function read(path, valid) {
    if (typeof path !== "string" || !/^[\w./-]+\.json$/.test(path)
        || path.startsWith("/") || path.split("/").includes("..")) throw new Error("Invalid search path");
    if (cache.has(path)) {
      const pending = cache.get(path);
      cache.delete(path);
      cache.set(path, pending);
      return pending;
    }
    const options = retries.has(path) ? { cache: "no-cache" } : undefined;
    const pending = fetch("data/" + path, options).then(async response => {
      if (!response.ok) throw new Error("Search request failed");
      const body = await response.json();
      if (body?.buildVersion !== catalog.buildVersion || !valid(body)) throw new Error("Invalid search shard");
      retries.delete(path);
      return body;
    }).catch(error => {
      if (cache.get(path) === pending) cache.delete(path);
      retries.add(path);
      throw error;
    });
    cache.set(path, pending);
    if (cache.size > 64) cache.delete(cache.keys().next().value);
    return pending;
  };
}

function getManifest(catalog) {
  const index = catalog.search;
  if (index?.schemaVersion !== 1 || index.encoding !== "tuple-v1" || !index.terms
      || typeof index.terms !== "object" || Array.isArray(index.terms)
      || !Number.isSafeInteger(index.pageSize) || index.pageSize < 1
      || !Number.isSafeInteger(index.count) || index.count < 0
      || !Array.isArray(index.pages) || index.pages.length !== Math.ceil(index.count / index.pageSize)) {
    throw new Error("The search index is unavailable");
  }
  return index;
}

export function searchAvailable(catalog) {
  try {
    getManifest(catalog);
    return true;
  } catch {
    return false;
  }
}

export async function loadSuggestionLabels(catalog) {
  const index = getManifest(catalog);
  if (!index.suggestions) return [];
  const { labels } = await repository(catalog)(index.suggestions, body => Array.isArray(body.labels)
    && body.labels.every(label => typeof label === "string"));
  return labels;
}

export function searchSuggestions(catalog, input, labels = []) {
  const query = normalizeSearch(input);
  if (query.length < 2) return [];
  const aliasLabels = catalog.search?.aliasLabels ?? [];
  const aliases = catalog.search?.aliases ?? {};
  const matches = [];
  const seen = new Set([query]);
  // All variants run the same expansion. Offer one spelling for the typed prefix.
  const alias = aliasLabels.find(label => normalizeSearch(label).startsWith(query));
  if (alias && normalizeSearch(alias) !== query) {
    seen.add(normalizeSearch(alias));
    matches.push(alias);
  }
  for (const label of labels) {
    if (matches.length >= 6) break;
    const key = normalizeSearch(label);
    if (!key.startsWith(query) || seen.has(key) || Object.hasOwn(aliases, key)) continue;
    seen.add(key);
    matches.push(label);
  }
  return matches;
}

function intersectPostings(left, right) {
  const common = [];
  let i = 0;
  let j = 0;
  while (i < left.length && j < right.length) {
    if (left[i] === right[j]) {
      common.push(left[i++]);
      j++;
    } else if (left[i] < right[j]) i++;
    else j++;
  }
  return common;
}

function validPostings(postings, count) {
  return Array.isArray(postings) && postings.every((id, i) => Number.isSafeInteger(id)
    && id >= 0 && id < count && (i === 0 || id > postings[i - 1]));
}

async function findDocuments(index, patterns, read, signal) {
  const termGroups = patterns.map(pattern => {
    if (pattern.exactPhrase) return [pattern.phrase];
    if (uuid.test(pattern.literal)) return [pattern.literal];
    return [...pattern.terms];
  });
  const terms = [...new Set(termGroups.flat())];
  const buckets = [...new Set(terms.map(searchBucket))];
  const shards = await mapLimited(buckets, bucket => {
    if (!Object.hasOwn(index.terms, bucket)) return null;
    return read(index.terms[bucket], ({ terms }) => terms && !Array.isArray(terms) && typeof terms === "object"
      && Object.values(terms).every(ids => validPostings(ids, index.count)));
  }, signal);
  const byBucket = new Map(buckets.map((bucket, i) => [bucket, shards[i]]));
  const postings = new Map(terms.map(term => {
    const lists = byBucket.get(searchBucket(term))?.terms;
    return [term, lists && Object.hasOwn(lists, term) ? lists[term] : []];
  }));
  const docs = new Map();
  for (const [pattern, group] of termGroups.entries()) {
    const [smallest, ...rest] = group.map(term => postings.get(term)).sort((a, b) => a.length - b.length);
    const matching = rest.reduce(intersectPostings, smallest);
    for (const id of matching) {
      if (!docs.has(id)) docs.set(id, []);
      docs.get(id).push(pattern);
    }
  }
  return docs;
}

function sourceTokens(value) {
  const folded = fold(value);
  return { folded, tokens: folded.match(words) ?? [] };
}

function matchField(text, field, pattern) {
  const { folded, tokens } = sourceTokens(text);
  const normalized = tokens.join(" ");
  const phrase = (" " + normalized + " ").includes(" " + pattern.phrase + " ");
  const exact = normalized === pattern.phrase;
  if (field === 0 && folded.trim() === pattern.literal) return { rank: 0, phrase };
  if (exact && (field === 1 || field === 2)) return { rank: 1, phrase };
  if (phrase) return { rank: 2, phrase };
  if (tokens.some(token => pattern.terms.has(token))) return { rank: 3, phrase };
  return null;
}

function bestMatch(fields, patterns) {
  let match;
  for (const pattern of patterns) {
    for (const [field, values] of fields.entries()) {
      for (const text of values) {
        const found = matchField(text, field, pattern);
        if (!found || (pattern.exactPhrase && !found.phrase)) continue;
        const score = found.rank * 20 + pattern.priority * 5 + field;
        if (!match || score < match.score) match = { ...found, text, field, score, pattern };
        if (score === 0) return match;
      }
    }
  }
  return match;
}

function decodeResult(row, patterns) {
  const [id, collectionId, title, types, start, end, people, subjects, descriptions, identifiers, map, cube,
    alternateTitles = []] = row;
  const time = start == null || end == null ? null : { start, end };
  const fields = [[id, ...identifiers], [...(title ? [title] : []), ...alternateTitles], people, subjects, descriptions];
  const match = bestMatch(fields, patterns);
  if (!match) return null;
  return { id, collectionId, title, types, time, map, cube, match };
}

function validResult(row) {
  if (!Array.isArray(row) || row.length !== 13) return false;
  const [id, collection, title, types, start, end, people, subjects, descriptions, identifiers, map, cube, titles] = row;
  return typeof id === "string" && typeof collection === "string" && (title === null || typeof title === "string")
    && ((start === null && end === null) || (Number.isSafeInteger(start) && Number.isSafeInteger(end) && start <= end))
    && typeof map === "boolean" && typeof cube === "boolean"
    && [types, people, subjects, descriptions, identifiers, titles].every(values => Array.isArray(values)
      && values.every(value => typeof value === "string"));
}

async function retrieve(catalog, query, phrase, signal) {
  const records = [];
  const index = getManifest(catalog);
  const read = repository(catalog);
  const aliasedName = index.aliases && Object.hasOwn(index.aliases, phrase);
  const aliases = aliasedName ? index.aliases[phrase] : [];
  const phrases = [...new Set([phrase, ...aliases])];
  const patterns = phrases.map((phrase, i) => ({
    phrase, literal: i === 0 ? fold(query).trim() : phrase,
    priority: i === 0 ? 0 : 1, exactPhrase: aliasedName, terms: new Set(phrase.split(" ")),
  }));
  const documents = await findDocuments(index, patterns, read, signal);
  const pages = new Map();
  for (const id of documents.keys()) {
    const page = Math.floor(id / index.pageSize);
    if (!pages.has(page)) pages.set(page, []);
    pages.get(page).push(id);
  }
  await mapLimited([...pages], async ([page, ids]) => {
    const start = page * index.pageSize;
    const length = Math.min(index.pageSize, index.count - start);
    const { objects } = await read(index.pages[page], body => body.start === start
      && Array.isArray(body.objects) && body.objects.length === length && body.objects.every(validResult));
    signal?.throwIfAborted();
    for (const id of ids) {
      const entry = decodeResult(objects[id - start], documents.get(id).map(i => patterns[i]));
      if (entry) records.push(entry);
    }
  }, signal);
  signal?.throwIfAborted();
  records.sort((a, b) => a.match.score - b.match.score || collator.compare(a.title ?? "", b.title ?? "")
    || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return records;
}

function increment(facet, value) {
  facet.set(value, (facet.get(value) ?? 0) + 1);
}

/** Search a catalogue without accessing collection shards. Result IDs retain relevance order. */
export async function searchRecords(catalog, state, { signal } = {}) {
  const records = [];
  const counts = { explorer: 0, map: 0, cube: 0 };
  const facets = { collection: new Map(), type: new Map(), date: new Map() };
  const phrase = normalizeSearch(state.query);
  if (!phrase) return { records, counts, facets };
  const key = fold(state.query).trim();
  const cached = latestResults.get(catalog);
  const matches = cached?.key === key ? cached.matches : await retrieve(catalog, state.query, phrase, signal);
  signal?.throwIfAborted();
  latestResults.set(catalog, { key, matches });
  const bounded = state.from != null || state.to != null;
  for (const record of matches) {
    const types = record.types.length ? record.types : [UNKNOWN_TYPE];
    const collection = !state.collection || state.collection === record.collectionId;
    const type = !state.type || types.includes(state.type);
    const date = record.time ? "dated" : "undated";
    const inBounds = !bounded || intersectsTime(record.time, state.from, state.to);
    const dated = (!state.date || state.date === date) && inBounds;
    if (type && dated) increment(facets.collection, record.collectionId);
    if (collection && dated) for (const key of types) increment(facets.type, key);
    // Choosing Undated clears the range inputs.
    if (collection && type && (inBounds || date === "undated")) increment(facets.date, date);
    if (!collection || !type || !dated) continue;
    records.push(record);
    if (record.map) counts.map++;
    if (record.cube) counts.cube++;
  }
  counts.explorer = records.length;
  return { records, counts, facets };
}

/** Keep all offsets in the original text so punctuation, spacing and diacritics remain visible. */
export function searchExcerpt({ text, field, pattern, phrase }, full = false) {
  const source = [...text.matchAll(/[\p{L}\p{N}\p{M}]+/gu)].flatMap(match => {
    const tokens = normalizeSearch(match[0]).split(" ").filter(Boolean);
    return tokens.map(token => ({ token, start: match.index, end: match.index + match[0].length }));
  });
  const sequence = pattern.phrase.split(" ");
  const first = phrase
    ? source.findIndex((entry, i) => sequence.every((token, offset) => source[i + offset]?.token === token))
    : source.findIndex(entry => pattern.terms.has(entry.token));
  const highlightStart = source[first]?.start ?? 0;
  const highlightEnd = source[first + (phrase ? sequence.length - 1 : 0)]?.end ?? 0;
  const start = full ? 0 : Math.max(0, highlightStart - 45);
  const end = full ? text.length : Math.min(text.length, Math.max(highlightEnd + 65, start + 140));
  return {
    label: fieldLabels[field],
    before: (start ? "…" : "") + text.slice(start, highlightStart),
    highlight: text.slice(highlightStart, highlightEnd),
    after: text.slice(highlightEnd, end) + (end < text.length ? "…" : ""),
  };
}
