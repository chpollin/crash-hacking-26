# FRONTEND-PLAN-01 Phase 3 (images): build plan

Snapshot of FRONTEND-01 at CLOSE-01 (2026-11-30): a build plan written by a fresh-context planner and not built. The design facts in force stand in [site/DESIGN.md](../../site/DESIGN.md); the lane's state in [frontend.md](frontend.md). Figures are those of `data/graph/S2` at backend 8a5f526.

Fresh-context planner, 2026-11-30, saved by frontend. Counts from data/graph/S2/records-0000.jsonld (7,892 records, 35 providers).

## 1. Field counts

| Provider | n | preview | iiifService (API) | manifest | manifest-only |
|---|---:|---:|---|---:|---:|
| Albertina | 300 | 300 | 300 (2) | 300 | 0 |
| READ-COOP (Transkribus) | 300 | 300 | 300 (2) | 0 | 0 |
| Volkskundemuseum Wien | 300 | 300 | 300 (2) | 300 | 0 |
| Wienbibliothek | 300 | 300 | 300 (2) | 299 | 0 |
| Mahler-Gesellschaft | 300 | 299 | 299 (3) | 299 | 0 |
| Franziskanerkloster Graz | 56 | 56 | 56 (3) | 56 | 0 |
| ACDH | 5 | 5 | 5 (3) | 5 | 0 |
| ÖGMN | 5 | 5 | 5 (3) | 0 | 0 |
| ÖNB | 300 | 300 | 0 | 300 (manifest v3, service v3) | 300 |
| Belvedere | 300 | 300 | 0 | 300 (manifest v2, service v2) | 300 |
| Universität Wien (Phaidra) | 300 | 300 | 0 | 300 (manifest v3, service v2) | 300 |
| 24 other providers | 5,427 | 5,427 | 0 | 0 | 0 |
| Total | 7,892 | 7,891 | 1,565 (v2 1,200, v3 365) | 2,159 | 900 |

- schema:image 0; kp:attribution 300 (all OÖ Landes-Kultur, CC BY-NC).
- Rights: CC0 4,288 (deed variants and concatenated duplicates), PDM 3,303, CC BY-NC 300, InC 1 (no preview, no IIIF). No-derivatives 0, so a fixture is needed.
- Preview hosts: 23 institution hosts, none Kulturpool. ACDH and Mahler previews are loris full/full originals.
- data/spacetime/iiif/services.json: every working service is IIIF level 2 with CORS `*`; ÖNB and Phaidra services echo the Origin. Manifests: CORS `*` (ARCHE, Belvedere, Albertina, Volkskundemuseum, Wienbibliothek) or Origin echo (ÖNB, Phaidra). The cache keeps headers only, so manifest fixtures are hand-written.

## 2. URL rules

- Base: `service.replace(/\/info\.json$/, "").replace(/\/+$/, "")`; never re-encode (Phaidra base contains `?IIIF=…`).
- Version: `rec.iiifApi` "2" or "3"; without it no IIIF, preview fallback.
- Thumbnail v2 and v3: `${base}/full/!${s},${s}/0/default.jpg`.
- Size: `s = bucket(ceil(cssBox × min(dpr, 2)))`, buckets 64, 128, 256, 512, 1024 cap. Card box 96 px → 256 at dpr 2; map mark ~20 px → 64.
- Crop: always full region; fit mode per record: non-ND "cover" on the map (canvas clip), "contain" in cards; ND always "contain", never overlaid.
- Zoom: OSD gets `${base}/info.json`; on failure `{type:"image", url: thumb 1024}`, then `{type:"image", url: preview}`.
- Manifest parsing: v3 `items[0].items[0].items[0].body` → `service[]` (ImageService2|3, id or @id, version from type/@context/profile), else body.id as static image; v2 `sequences[0].canvases[0].images[0].resource.service`. Also label, canvas count, requiredStatement (v3) / attribution (v2), rights / license. Version per service (Phaidra: v3 manifest, v2 service).
- Priority: thumbnail IIIF service → preview; zoom iiifService → manifest's service → preview as plain image. Never fetch a manifest when a service exists (ACDH manifests up to 600 KB).

## 3. Rights

- `rec.preview` non-null is the image gate's verdict (pipeline/normalise.py). No preview → no thumbnail, no IIIF, no zoom, even with IIIF fields. No second rights regex in the client.
- Attribution always: kp:attribution or "Bild: <providerName>", licence pill linked to rightsUri; in the dialog also the manifest's requiredStatement.
- ND: whole image, no crop, no overlay, no rotation or flip.

## 4. Modules

- `site/shared/iiif.js` (new, pure): imageService(rec) → {base, api}|null; sizedUrl(base, api, px); bucket(cssPx, dpr); thumbUrls(rec, cssPx); fitMode(rec, where); parseManifest(json); resolveManifest(url, {signal}) (credentials omit, 8 s timeout, one promise per URL per session); zoomSource(rec) → Promise<{tileSource, fallbacks, statement, canvases}>.
- `site/shared/images.js` (new loader): load(url, {priority, signal}) → Promise<HTMLImageElement>; loadFirst(urls, opts); peek(url). 6 active, 3 per host, LRU ~400, failed URLs not retried, AbortSignal cancels queued items, uses `<img>` (no fetch, no CORS).
- `site/shared/zoom.js` (new, dynamic import on click): openZoom(rec, opener). Builds the dialog in JS (index.html untouched); injects zoom.css and OSD as a classic script via `new URL("../vendor/openseadragon/openseadragon.min.js", import.meta.url)`, memoised. OSD options: drawer "canvas", crossOriginPolicy false, showNavigationControl false, no rotation or flip, homeFillsViewer false, visibilityRatio 1, maxZoomPixelRatio 2, animationTime 0 under reduced motion; capture keydown swallows r/R/f/F. Own icon toolbar "Vergrößern", "Verkleinern", "Ganzes Bild", "Schließen (Esc)". Viewer aria-label "Bildansicht: <Titel>. Plus und Minus zoomen, Pfeiltasten verschieben, 0 zeigt das ganze Bild." Live status "Bild wird geladen …" / "Bild nicht erreichbar" / "Vorschaubild (ohne Zoom)". Footer: licence pill, attribution, requiredStatement, links Institution and IIIF-Manifest, "Seite 1 von n". Focus to viewer on open; on close viewer.destroy() and focus the opener or `#rec-<id> .rec-zoom` after a re-render.
- `site/shared/zoom.css` (new): @layer components, tokens only, full screen below 45rem, controls ≥ 44 px.
- `site/shared/panel.js`: thumbnail through images.js with thumbUrls(rec, 96); thumbnail as `<button class="rec-zoom" aria-label="Bild vergrößern: <Titel>" data-tip="Bild vergrößern">`; failure = empty block plus hidden "Bild nicht erreichbar"; link row "IIIF" (aria-label "IIIF-Manifest: <Titel>") when manifest exists.
- `site/geo/cube.js`: thumb() replaced by the loader with thumbUrls(rec, s.r*2); load only on-screen marks; redraw on ready; never getImageData/toDataURL.
- `site/shared/dom.js`: icons lupe, zoomIn, zoomOut, full.

## 5. Exporter

- Per record `iiifService`, `iiifApi` (kp:iiifImageApi), `manifest`, unchanged. Refuse a record with any IIIF field and no kp:preview (contract check, not a second rights gate). Document in DESIGN.md export contract. ~150 bytes per IIIF record.

## 6. Work packages (disjoint files)

| WP | Files | Depends on |
|---|---|---|
| WP1 Exporter | site/build_site_data.py, tests/site/test_build_site_data.py | Phase 0 committed |
| WP2 IIIF core | site/shared/iiif.js, site/shared/images.js, tests/site/iiif.mjs, tests/site/test_iiif.py, tests/site/fixtures/manifests/{onb-v3,belvedere-v2,phaidra-v3-v2service,arche-v2}.json | none; freeze API first |
| WP3 Drawer | site/shared/panel.js, site/shared/app.css, site/shared/dom.js | WP2, Phase 0 |
| WP4 Zoom dialog | site/shared/zoom.js, site/shared/zoom.css | WP2 |
| WP5 Map thumbnails | site/geo/cube.js | WP2 |
| WP6 Docs and checks | site/DESIGN.md, data/site/design/phase3-*.png, a CC BY-ND fixture in tests/site/fixtures/graph-stub.jsonl | WP1–5 |

## 7. Acceptance

- Node unit tests run from pytest (skip without node): Albertina v2 at 128 → `…/full/!128,128/0/default.jpg`; loris v3; trailing slash and /info.json stripped; Phaidra `?IIIF=` kept; buckets, dpr cap 2, ND → contain; no preview → null even with a service; missing API → preview only. Manifest parsing v2, v3, v3 with v2 service, requiredStatement/attribution. Loader with fake Image: ≤ 6 active, ≤ 3 per host, failed not retried, cache hit same element, abort removes queued. Exporter: pass-through, IIIF without preview refused, deterministic, no InC/NKC/missing-rights record with preview or IIIF.
- Rendered at 1280×800 and 360×740: Albertina, Mahler, ÖNB cards request `!256,256` (`!128,128` at dpr 1), no full/full, no kulturpool.at image; no openseadragon.min.js or manifest request before a zoom click, once per session after; 40-card drawer ≤ 6 concurrent image requests, reopening 0 new requests; blocked host → empty block and "Bild nicht erreichbar", layout unchanged; dialog tiles for v2, v3 and manifest-only; licence and attribution visible without scrolling; 360 px full screen, targets ≥ 44 px; ND fixture whole, uncropped, no rotation; OÖ CC BY-NC attribution in card and dialog.
- Keyboard: Tab to thumbnail button, Enter opens; focus in viewer, + − 0 arrows work, r and f inert; Tab trapped (showModal); Escape closes, focus back to the same thumbnail also after a drawer re-render; every icon button named.

## 8. Open decisions (recommendation first)

1. Manifest-only records: resolve at runtime on zoom only, session cache (recommended); the exporter alternative means one request per record against ÖNB, Belvedere and Phaidra and breaks the offline exporter.
2. Preview-only records (69 %): plain enlarged view in the same dialog without OSD (recommended); alternative no zoom button.
3. Multi-canvas manifests: first canvas plus "Seite 1 von n" and the manifest link (recommended).
4. Rights guard: one gate (preview) plus the exporter's contract refusal and a test (recommended).
5. Crop in the browser (recommended).
6. IIIF before preview for thumbnails (recommended; ACDH previews are full-size originals).

## 9. Risks

- OSD 6 WebGL drawer with tainted tiles: force drawer "canvas".
- OSD UMD bundle as ES module fails: load as classic script.
- info.json @id mismatch (Belvedere, Phaidra): fall back to a plain image.
- OSD key handler swallowing Escape or Tab: verify.
- Manifest services probed with 3 records each: failure state and fallbacks.
- Load on institution servers: per-host cap, fixed buckets, no prefetch.
- No ND record in S2: fixture.
- Phase 0 edits to panel.js, app.css, build_site_data.py: start WP1 and WP3 after the Phase 0 commit.
