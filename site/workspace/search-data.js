import { intersectsTime, UNKNOWN_TYPE } from "./selection.js";
import { workspaceDataUrl } from "./data-url.js";
import { createRepository } from "./data.js";
import { matchesProposalMask, proposalMask } from "./proposal-filter.js";
import { withArchivedPlace } from "./rome-evidence.js";

const repositories = new WeakMap();
const singlePageResults = new WeakMap();
const broadResults = new WeakMap();
const encoder = new TextEncoder();
const words = /[\p{L}\p{N}]+/gu;
const fieldLabels = ["Identifier", "Title", "Supplied name", "Subject", "Description"];
const collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const prefixTerm = /[\p{L}\p{N}]+\*?/gu;

export class SearchQueryError extends Error {}

function fold(value) {
  return String(value ?? "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/ß/g, "ss");
}

export function normalizeSearch(value) {
  return (fold(value).match(words) ?? []).join(" ");
}

/**
 * The index folds umlauts to their base vowel, so "Mürz" and "Murz" match and "Muerz" does not.
 * Returns the query with umlauts, or null when it holds no such spelling. Only for a query without
 * results, because "ue" also occurs in words without an umlaut.
 */
export function umlautSpelling(query) {
  const umlauts = { a: "ä", o: "ö", u: "ü", A: "Ä", O: "Ö", U: "Ü" };
  const spelled = query.replace(/([aouAOU])e/g, (_, vowel) => umlauts[vowel]);
  return spelled === query ? null : spelled;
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
      results[current] = await task(items[current], current);
    }
  }
  await Promise.all(Array.from({ length: Math.min(6, items.length) }, worker));
  return results;
}

function repository(catalog) {
  if (!repositories.has(catalog)) repositories.set(catalog, { cache: new Map(), retries: new Set() });
  const { cache, retries } = repositories.get(catalog);
  return async function read(path, valid, { retain = true } = {}) {
    if (typeof path !== "string" || !/^[\w./-]+\.json$/.test(path)
        || path.startsWith("/") || path.split("/").includes("..")) throw new Error("Invalid search path");
    if (cache.has(path)) {
      const pending = cache.get(path);
      cache.delete(path);
      cache.set(path, pending);
      return pending;
    }
    const options = retries.has(path) ? { cache: "no-cache" } : undefined;
    const pending = fetch(workspaceDataUrl(path), options).then(async response => {
      if (!response.ok) throw new Error("Search request failed");
      const body = await response.json();
      if (body?.buildVersion !== catalog.buildVersion || !valid(body)) throw new Error("Invalid search shard");
      retries.delete(path);
      if (!retain && cache.get(path) === pending) cache.delete(path);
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
    if (pattern.groups) return pattern.groups;
    if (pattern.exactPhrase) return [[pattern.phrase]];
    if (uuid.test(pattern.literal)) return [[pattern.literal]];
    return [...pattern.terms].map(term => [term]);
  });
  const terms = [...new Set(termGroups.flat(2))];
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
    const [smallest, ...rest] = group.map(alternatives => {
      if (alternatives.length === 1) return postings.get(alternatives[0]);
      return [...new Set(alternatives.flatMap(term => postings.get(term)))].sort((a, b) => a - b);
    }).sort((a, b) => a.length - b.length);
    const matching = rest.reduce(intersectPostings, smallest);
    for (const id of matching) {
      if (!docs.has(id)) docs.set(id, []);
      docs.get(id).push(pattern);
    }
  }
  return docs;
}

async function prefixPattern(index, query, read, signal) {
  const tokens = fold(query).match(prefixTerm) ?? [];
  const wildcardTokens = tokens.filter(token => token.endsWith("*"));
  if (/\*[\p{L}\p{M}\p{N}]/u.test(query) || wildcardTokens.length !== query.split("*").length - 1
      || wildcardTokens.some(token => [...token].length < 4)) {
    throw new SearchQueryError("Put * after at least three letters or digits, as in radier*.");
  }
  if (!index.prefixes) throw new SearchQueryError("This release has no prefix index. Search without *.");
  const groups = await mapLimited(tokens, async token => {
    if (!token.endsWith("*")) return [token];
    const prefix = token.slice(0, -1);
    const path = index.prefixes[searchBucket([...prefix].slice(0, 2).join(""))];
    if (!path) return [];
    const { words: vocabulary } = await read(path, body => Array.isArray(body.words)
      && body.words.every(word => typeof word === "string"));
    return vocabulary.filter(word => word.startsWith(prefix));
  }, signal);
  return { phrase: normalizeSearch(query), literal: fold(query), priority: 0, terms: new Set(groups.flat()), groups };
}

function sourceTokens(value) {
  const folded = fold(value);
  return { folded, tokens: folded.match(words) ?? [] };
}

function matchField(text, field, pattern) {
  if (pattern.wordMatch) {
    const folded = fold(text);
    if (field === 0 && folded.trim() === pattern.literal) return { rank: 0, phrase: true };
    if (!pattern.wordMatch.test(folded)) return null;
    const exactName = (field === 1 || field === 2) && pattern.wholeField.test(folded);
    return { rank: exactName ? 1 : 2, phrase: true };
  }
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

async function loadDirectResults(term, direct, indexCount, pattern, read, signal) {
  const { count, pageSize, pages } = direct;
  if (!Number.isSafeInteger(count) || count < 1 || count > indexCount
      || !Number.isSafeInteger(pageSize) || pageSize < 1 || !Array.isArray(pages)
      || pages.length !== Math.ceil(count / pageSize) || new Set(pages).size !== pages.length) {
    throw new Error("Invalid direct search manifest");
  }
  const groups = await mapLimited(pages, async (path, page) => {
    const start = page * pageSize;
    const length = Math.min(pageSize, count - start);
    const valid = body => body.term === term && body.start === start
      && Array.isArray(body.objects) && body.objects.length === length && body.objects.every(validResult);
    // Keep decoded hits in the query cache and leave the larger source pages to the HTTP cache.
    const { objects } = await read(path, valid, { retain: false });
    signal?.throwIfAborted();
    return objects.map(row => decodeResult(row, [pattern])).filter(Boolean);
  }, signal);
  return groups.flat();
}

export function searchUsesVariants(catalog, query) {
  return !query.includes("*") && Object.hasOwn(catalog.search?.aliases ?? {}, normalizeSearch(query));
}

async function retrieve(catalog, query, phrase, aliasedName, signal) {
  const index = getManifest(catalog);
  const read = repository(catalog);
  const aliases = aliasedName ? index.aliases[phrase] : [];
  const phrases = [...new Set([phrase, ...aliases])];
  const patterns = query.includes("*") ? [await prefixPattern(index, query, read, signal)] : phrases.map((phrase, i) => ({
    phrase, literal: i === 0 ? fold(query).trim() : phrase,
    priority: i === 0 ? 0 : 1, exactPhrase: aliasedName, terms: new Set(phrase.split(" ")),
  }));
  for (const pattern of patterns) {
    if (pattern.groups || pattern.phrase.length !== 1) continue;
    // A folded single letter or digit can match in place.
    // This avoids allocating a token array for every field in a broad posting list.
    const boundary = "[^\\p{L}\\p{N}]";
    pattern.wordMatch = new RegExp(`(?:^|${boundary})${pattern.phrase}(?:$|${boundary})`, "u");
    pattern.wholeField = new RegExp(`^${boundary}*${pattern.phrase}${boundary}*$`, "u");
  }
  const direct = index.direct && Object.hasOwn(index.direct, phrase) && index.direct[phrase];
  const records = direct && !aliasedName && !query.includes("*")
    ? await loadDirectResults(phrase, direct, index.count, patterns[0], read, signal)
    : await loadPostingResults(index, patterns, read, signal);
  signal?.throwIfAborted();
  records.sort((a, b) => a.match.score - b.match.score || collator.compare(a.title ?? "", b.title ?? "")
    || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return records;
}

async function loadPostingResults(index, patterns, read, signal) {
  const records = [];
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
  return records;
}

function increment(facet, value) {
  facet.set(value, (facet.get(value) ?? 0) + 1);
}

/** Search catalogue text. Result IDs retain relevance order through refinements. */
export async function searchRecords(catalog, state, { signal, allowedIds } = {}) {
  const records = [];
  const counts = { explorer: 0, map: 0, cube: 0 };
  const facets = { collection: new Map(), type: new Map(), date: new Map() };
  const phrase = normalizeSearch(state.query);
  if (!state.query?.trim() && state.proposalField && allowedIds?.size !== 0) {
    return searchAllProposals(catalog, state, signal, allowedIds);
  }
  if ((!phrase && !state.query?.includes("*")) || allowedIds?.size === 0) return { records, counts, facets };
  const aliasedName = state.mode !== "text" && searchUsesVariants(catalog, state.query);
  const key = JSON.stringify([fold(state.query).trim(), aliasedName]);
  const cached = [singlePageResults.get(catalog), broadResults.get(catalog)].find(entry => entry?.key === key);
  const matches = cached ? cached.matches : await retrieve(catalog, state.query, phrase, aliasedName, signal);
  signal?.throwIfAborted();
  // Keep one multi-page result through narrow refinements without retaining two broad searches.
  const cache = matches.length > catalog.search.pageSize ? broadResults : singlePageResults;
  cache.set(catalog, { key, matches });
  return filterProposalSearchRecords(catalog, matches, state, { signal, allowedIds });
}

async function readProposalIndex(read, collection) {
  const body = await read(collection.proposalIndex, body => body.collectionId === collection.id
    && body.schemaVersion === 1 && body.records && typeof body.records === "object"
    && !Array.isArray(body.records) && Object.values(body.records).every(row => Array.isArray(row)
      && row.length === 6 && Number.isInteger(row[0]) && row[0] >= 1 && row[0] <= 63
      && Array.isArray(row[2]) && Number.isInteger(row[5]) && row[5] >= 0 && row[5] < collection.details.length));
  return body.records;
}

async function readProposalDetails(read, path) {
  return (await read(path, body => body.objects && typeof body.objects === "object", { retain: false })).objects;
}

async function searchAllProposals(catalog, state, signal, allowedIds) {
  const matches = [];
  const read = repository(catalog);
  for (const collection of catalog.collections) {
    signal?.throwIfAborted();
    if (collection.proposalIndex) {
      const entries = await readProposalIndex(read, collection);
      for (const [id, [mask, title, types, start, end, detail]] of Object.entries(entries)) {
        if ((!allowedIds || allowedIds.has(id)) && matchesProposalMask(mask, state)) {
          matches.push({ id, collectionId: collection.id, title, types, time: start == null || end == null ? null : { start, end }, detail });
        }
      }
    } else {
      await mapLimited(collection.details, async (path, detail) => {
        const objects = await readProposalDetails(read, path);
        for (const object of Object.values(objects)) {
          if ((!allowedIds || allowedIds.has(object.id)) && matchesProposalMask(proposalMask(withArchivedPlace(object)), state)) {
            const { id, collectionId, title, types, time } = object;
            matches.push({ id, collectionId, title, types, time, detail });
          }
        }
      }, signal);
    }
  }
  signal?.throwIfAborted();
  matches.sort((a, b) => collator.compare(a.title ?? "", b.title ?? "") || a.id.localeCompare(b.id));
  return filterSearchRecords(matches, state);
}

/** Older exports can use their full detail shards until a proposal index is generated. */
async function detailProposalMasks(catalog, collection, rows, read, signal) {
  const objects = rows.every(row => Number.isInteger(row.detail)) ? rows
    : await createRepository(catalog).lookup(rows.map(row => row.id));
  if (objects.length !== rows.length) throw new Error("Missing proposal evidence");
  const byPage = new Map();
  for (const object of objects) {
    const path = collection.details[object.detail];
    if (!byPage.has(path)) byPage.set(path, []);
    byPage.get(path).push(object.id);
  }
  const masks = Object.create(null);
  await mapLimited([...byPage], async ([path, ids]) => {
    const objects = await readProposalDetails(read, path);
    for (const id of ids) {
      const detail = objects[id];
      if (detail?.id !== id) throw new Error("Missing proposal evidence");
      masks[id] = proposalMask(withArchivedPlace(detail));
    }
  }, signal);
  return masks;
}

export async function filterProposalSearchRecords(catalog, matches, state, { signal, allowedIds } = {}) {
  if (!state.proposalField) return filterSearchRecords(matches, state, allowedIds);
  const candidates = Array.isArray(matches) ? matches : [...matches];
  const byCollection = new Map();
  for (const row of candidates) {
    if (allowedIds && !allowedIds.has(row.id)) continue;
    if (!byCollection.has(row.collectionId)) byCollection.set(row.collectionId, []);
    byCollection.get(row.collectionId).push(row);
  }
  const read = repository(catalog);
  const ids = new Set();
  for (const [collectionId, rows] of byCollection) {
    signal?.throwIfAborted();
    const collection = catalog.collections.find(row => row.id === collectionId);
    if (!collection) throw new Error("Unknown proposal collection");
    if (collection.proposalIndex) {
      const entries = await readProposalIndex(read, collection);
      for (const { id } of rows) {
        if (Object.hasOwn(entries, id) && matchesProposalMask(entries[id][0], state)) ids.add(id);
      }
    } else {
      const masks = await detailProposalMasks(catalog, collection, rows, read, signal);
      for (const { id } of rows) if (matchesProposalMask(masks[id], state)) ids.add(id);
    }
  }
  signal?.throwIfAborted();
  return filterSearchRecords(candidates, state, ids);
}

export function filterSearchRecords(matches, state, allowedIds) {
  const records = [];
  const counts = { explorer: 0, map: 0, cube: 0 };
  const facets = { collection: new Map(), type: new Map(), date: new Map() };
  const bounded = state.from != null || state.to != null;
  for (const record of matches) {
    if (allowedIds && !allowedIds.has(record.id)) continue;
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
  const ranges = [];
  for (const [i, entry] of source.entries()) {
    const matches = phrase ? sequence.every((token, offset) => source[i + offset]?.token === token)
      : pattern.terms.has(entry.token);
    if (!matches) continue;
    const end = source[i + (phrase ? sequence.length - 1 : 0)].end;
    const previous = ranges.at(-1);
    if (previous && entry.start < previous.end) previous.end = Math.max(previous.end, end);
    else ranges.push({ start: entry.start, end });
  }
  const { start: highlightStart = 0, end: highlightEnd = 0 } = ranges[0] ?? {};
  const start = full ? 0 : Math.max(0, highlightStart - 45);
  const end = full ? text.length : Math.min(text.length, Math.max(highlightEnd + 65, start + 140));
  const parts = [];
  let cursor = start;
  for (const range of ranges) {
    if (range.start >= end) break;
    parts.push({ text: text.slice(cursor, range.start) }, { text: text.slice(range.start, Math.min(range.end, end)), hit: true });
    cursor = Math.min(range.end, end);
  }
  if (start) parts.unshift({ text: "…" });
  parts.push({ text: text.slice(cursor, end) + (end < text.length ? "…" : "") });
  return {
    label: fieldLabels[field],
    parts,
    before: (start ? "…" : "") + text.slice(start, highlightStart),
    highlight: text.slice(highlightStart, highlightEnd),
    after: text.slice(highlightEnd, end) + (end < text.length ? "…" : ""),
  };
}
