"""Probe the IIIF endpoints of the records once per institution and URL pattern (task IIIF-01).

Input: the stage-1 records (`data/spacetime/S2/records.jsonl`) with
`iiifDelivered`, the service and manifest the export delivers for a shown image
before this table filters them, so that rerunning the probe after normalise
probes the same records again.
Output under `data/spacetime/iiif/`:
- `services.json`: one entry per image service URL pattern (a URL prefix), so a
  record's `kp:iiifService` maps to one entry by longest prefix (`lookup`);
  manifest-only groups stand apart under `manifestOnly`;
- `report.md`: a compact table per institution and the failed probes.

The probe describes endpoints only; whether an image may be shown is decided by
the rights rule in knowledge/plan.md, which this module does not touch.

Records are grouped by provider and service host. Per group the first
`PROBES` records by sha256 of their `@id` are probed: `info.json` and the
manifest for each, and one small derivative (`/full/200,/0/default.jpg`) for
the first. Where a loaded manifest does not declare the record's service, the
first image service it does declare is probed once (info.json and derivative)
and reported as `manifestService`. Requests are sequential, at least one second apart per host, with a
20 s timeout (one retry at 60 s after a timeout) and Retry-After honoured; every
answer except a timeout (status, selected headers, JSON body, error class) is frozen under `cache/` keyed by the URL's sha256, so
`--offline` reproduces `services.json` byte for byte without network. The
reconcile Fetcher returns bodies only, without status or headers, so this
module carries its own minimal fetcher.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import (
    OUT,
    display_path,
    read_jsonl,
    write_atomic,
    write_json,
)

USER_AGENT = "crash-hacking-26-pipeline/0.1"
# A neutral origin, so servers that answer CORS only on a cross-origin request show it.
ORIGIN = "https://example.org"
IIIF_OUT = OUT / "iiif"
CACHE = IIIF_OUT / "cache"
RECORDS = OUT / "S2" / "records.jsonl"
PROBES = 3
MAX_REQUESTS = 150
TIMEOUT = 20
# A timeout says nothing about the endpoint: one more try with a longer wait, and if that also
# times out the answer is not frozen, so a later run asks again instead of keeping a false failure.
TIMEOUT_RETRY = 60
ATTEMPTS = 3
KEPT_HEADERS = ("content-type", "access-control-allow-origin", "retry-after", "content-length")
NEVER_HOSTS = ("api.kulturpool.at",)


@dataclass
class Fetcher:
    """Sequential GET with per-host pacing, a request budget and a frozen file cache."""

    cache_root: Path = CACHE
    offline: bool = False
    min_interval: float = 1.0
    budget: int = MAX_REQUESTS
    sent: int = 0
    stats: Counter = field(default_factory=Counter)
    _last: dict = field(default_factory=dict)

    def path(self, url: str) -> Path:
        return self.cache_root / f"{hashlib.sha256(url.encode('utf-8')).hexdigest()}.json"

    def get(self, url: str, kind: str) -> dict | None:
        """The frozen answer for url ({url, status, headers, body, ...}), or None without one."""
        path = self.path(url)
        if path.exists():
            self.stats["cache-hit"] += 1
            return json.loads(path.read_text(encoding="utf-8"))
        if self.offline:
            self.stats["cache-miss-offline"] += 1
            return None
        if urllib.parse.urlsplit(url).hostname in NEVER_HOSTS:
            raise ValueError("the Kulturpool API is never probed")
        if self.sent >= self.budget:
            self.stats["skipped-budget"] += 1
            return None
        answer = self._fetch(url, kind)
        if answer.get("error") == "TimeoutError":
            self.stats["timeout-not-frozen"] += 1
            return answer
        write_atomic(path, json.dumps(answer, ensure_ascii=False, indent=1) + "\n")
        self.stats["fetched"] += 1
        return answer

    def _fetch(self, url: str, kind: str) -> dict:
        host = urllib.parse.urlsplit(url).netloc
        accept = "image/jpeg,image/*" if kind == "image" else "application/ld+json,application/json"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept, "Origin": ORIGIN})
        answer: dict = {"url": url}
        timeout, timed_out = TIMEOUT, False
        for attempt in range(ATTEMPTS):
            wait = self.min_interval - (time.monotonic() - self._last.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            self._last[host] = time.monotonic()
            self.sent += 1
            answer = {"url": url, "retrieved": datetime.now(UTC).isoformat(timespec="seconds")}
            retry_after = None
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    answer |= _read(response, response.status, kind)
                    return answer
            except urllib.error.HTTPError as exc:
                answer |= _read(exc, exc.code, kind)
                header = exc.headers.get("Retry-After", "") if exc.headers else ""
                if exc.code in (429, 503) and header.isdigit() and attempt < ATTEMPTS - 1 and self.sent < self.budget:
                    retry_after = min(int(header), 60)
                else:
                    return answer
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as exc:
                timeout_error = isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)
                # Only the class is kept, never the exception text (it may echo hosts or paths).
                answer |= {"status": None, "error": "TimeoutError" if timeout_error else type(exc).__name__}
                if not timeout_error or timed_out or self.sent >= self.budget:
                    return answer
                timeout, timed_out = TIMEOUT_RETRY, True
                continue
            time.sleep(retry_after)
        return answer


def _read(response, status: int, kind: str) -> dict:
    headers = {name: response.headers.get(name) for name in KEPT_HEADERS if response.headers.get(name) is not None}
    raw = response.read()
    out: dict = {"status": status, "finalUrl": response.geturl(), "headers": headers, "bytes": len(raw)}
    if kind == "image":
        out["body"] = None
        return out
    try:
        out["body"] = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        out["body"] = None
        out["bodyKind"] = "non-json"
    return out


def service_base(service: str) -> str:
    """The image service id: the record's URL without a trailing `/info.json` or slash."""
    base = service.strip().rstrip("/")
    return base.removesuffix("/info.json")


def url_pattern(urls: list[str]) -> str:
    """The fixed part of the urls: their common prefix (for one url, all but its identifier), cut after its last `/` or `=`."""
    prefix = service_base(urls[0]) if len(urls) == 1 else urls[0]
    if len(urls) == 1:
        return prefix[: max(prefix.rfind("/"), prefix.rfind("=")) + 1]
    for url in urls[1:]:
        while not url.startswith(prefix):
            prefix = prefix[:-1]
    return prefix[: max(prefix.rfind("/"), prefix.rfind("=")) + 1]


def _version(context: object, prefix: str) -> str | None:
    contexts = context if isinstance(context, list) else [context]
    for value in contexts:
        match = re.search(rf"iiif\.io/api/{prefix}/(\d)", value) if isinstance(value, str) else None
        if match:
            return match.group(1)
    return None


def analyse_info(body: object) -> dict:
    """Version, level, size limits and tiling of an Image API info.json."""
    if not isinstance(body, dict):
        return {"version": None}
    version = _version(body.get("@context"), "image")
    if version is None and str(body.get("type", "")).startswith("ImageService"):
        version = str(body["type"])[-1]
    profile = body.get("profile")
    profiles = profile if isinstance(profile, list) else [profile]
    level = None
    limits: dict = {}
    for item in profiles:
        if isinstance(item, str) and level is None:
            match = re.search(r"level([0-2])", item)
            level = int(match.group(1)) if match else None
        elif isinstance(item, dict):
            limits |= {k: item[k] for k in ("maxWidth", "maxHeight", "maxArea") if k in item}
    limits |= {k: body[k] for k in ("maxWidth", "maxHeight", "maxArea") if k in body}
    return {
        "version": version,
        "id": body.get("id") or body.get("@id"),
        "level": level,
        "maxWidth": limits.get("maxWidth"),
        "maxHeight": limits.get("maxHeight"),
        "maxArea": limits.get("maxArea"),
        "width": body.get("width"),
        "height": body.get("height"),
        "sizes": bool(body.get("sizes")),
        "tiles": bool(body.get("tiles")),
    }


def _schemeless(url: str) -> str:
    return re.sub(r"^https?://", "", url)


def _is_image_service(node: dict) -> bool:
    context = json.dumps(node.get("@context", ""))
    return (
        "iiif.io/api/image" in context
        or str(node.get("type") or node.get("@type") or "").startswith("ImageService")
        or "iiif.io/api/image" in json.dumps(node.get("profile", ""))
    )


def manifest_services(body: object) -> list[str]:
    """Ids of the image services a manifest declares (v2 and v3), in document order, without duplicates."""
    found: list[str] = []

    def walk(node: object, under_service: bool) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item, under_service)
        elif isinstance(node, dict):
            ident = node.get("id") or node.get("@id")
            if under_service and isinstance(ident, str) and _is_image_service(node) and ident not in found:
                found.append(ident)
            for key, value in node.items():
                walk(value, key == "service")

    walk(body, False)
    return found


def same_service(a: str, b: str) -> bool:
    """Equal service ids up to scheme, percent-encoding and a trailing slash or `/info.json`."""
    return _schemeless(urllib.parse.unquote(service_base(a))) == _schemeless(urllib.parse.unquote(service_base(b)))


def analyse_manifest(body: object, base: str | None) -> dict:
    """Presentation API version of a manifest, its first image service, and whether it declares the record's service."""
    if not isinstance(body, dict):
        return {"version": None, "referencesService": None, "firstService": None}
    services = manifest_services(body)
    return {
        "version": _version(body.get("@context"), "presentation"),
        "referencesService": any(same_service(base, s) for s in services) if base else None,
        "firstService": services[0] if services else None,
    }


def load_records(path: Path) -> list[dict]:
    """Stage-1 records with a delivered IIIF service or manifest: {id, provider, service, manifest}."""
    rows = []
    for record in read_jsonl(path):
        delivered = record.get("iiifDelivered") or {}
        service = (delivered.get("service") or "").strip() or None
        manifest = (delivered.get("manifest") or "").strip() or None
        if service or manifest:
            rows.append({"id": f"kp:record/{record['id']}", "provider": f"kp:collection/{record['providerSlug']}",
                         "service": service, "manifest": manifest})  # fmt: skip
    return rows


def group_records(rows: list[dict]) -> dict[tuple[str, str, str], list[dict]]:
    """(provider, kind, host) -> records; kind `service` or, without a service, `manifest`."""
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for row in rows:
        kind, url = ("service", row["service"]) if row["service"] else ("manifest", row["manifest"])
        groups[(row["provider"], kind, urllib.parse.urlsplit(url).netloc)].append(row)
    return dict(sorted(groups.items()))


def _pick(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda r: hashlib.sha256(r["id"].encode("utf-8")).hexdigest())[:PROBES]


def _ok_json(answer: dict | None) -> bool:
    return bool(answer) and answer.get("status") == 200 and isinstance(answer.get("body"), dict)


def _failure(answer: dict | None, url: str) -> dict | None:
    if answer is None:
        return {"url": url, "status": None, "error": "not-fetched"}
    if answer.get("status") == 200 and (answer.get("body") is not None or answer.get("bodyKind") is None):
        return None
    reason = answer.get("error") or ("non-json" if answer.get("bodyKind") else None)
    return {"url": url, "status": answer.get("status"), "error": reason}


def _probe_service(base: str, fetcher: Fetcher, with_image: bool, track: dict) -> tuple[dict, dict | None]:
    """info.json of one image service and, if asked, one small derivative."""
    info_url = f"{base}/info.json"
    answer = fetcher.get(info_url, "info")
    info = {
        "url": info_url,
        "status": answer.get("status") if answer else None,
        "cors": (answer or {}).get("headers", {}).get("access-control-allow-origin"),
    } | (analyse_info(answer.get("body")) if _ok_json(answer) else {"version": None})
    if info.get("id"):
        # loris.acdh answers with an id on arche-iiifimage; a viewer then requests tiles there.
        info["idMatches"] = same_service(info["id"], base)
    track["failures"].append(_failure(answer, info_url))
    track["dates"].add((answer or {}).get("retrieved", "")[:10])
    if not with_image:
        return info, None
    image_url = f"{base}/full/200,/0/default.jpg"
    answer = fetcher.get(image_url, "image")
    content_type = (answer or {}).get("headers", {}).get("content-type")
    image = {
        "url": image_url,
        "status": answer.get("status") if answer else None,
        "contentType": content_type,
        "ok": bool(answer) and answer.get("status") == 200 and str(content_type).startswith("image/"),
    }
    if not image["ok"]:
        track["failures"].append(
            {"url": image_url, "status": image["status"], "error": (answer or {}).get("error") or content_type}
        )
    track["dates"].add((answer or {}).get("retrieved", "")[:10])
    return info, image


def probe_group(rows: list[dict], kind: str, fetcher: Fetcher) -> dict:
    """Probe the chosen records of one group; returns the group's summary."""
    probes: list[dict] = []
    track: dict = {"failures": [], "dates": set()}
    image = None
    for row in _pick(rows):
        probe: dict = {"record": row["id"]}
        base = service_base(row["service"]) if row["service"] else None
        if base:
            probe["info"], derivative = _probe_service(base, fetcher, image is None, track)
            image = image or derivative
        if row["manifest"]:
            answer = fetcher.get(row["manifest"], "manifest")
            probe["manifest"] = {
                "url": row["manifest"],
                "status": answer.get("status") if answer else None,
                "contentType": (answer or {}).get("headers", {}).get("content-type"),
            } | (
                analyse_manifest(answer.get("body"), base)
                if _ok_json(answer)
                else {"version": None, "referencesService": None, "firstService": None}
            )
            track["failures"].append(_failure(answer, row["manifest"]))
            track["dates"].add((answer or {}).get("retrieved", "")[:10])
        probes.append(probe)

    infos = [p["info"] for p in probes if "info" in p]
    manifests = [p["manifest"] for p in probes if "manifest" in p]
    loaded = [m for m in manifests if m["version"]]
    versions = sorted({i["version"] for i in infos if i["version"] in ("2", "3")})
    info_ok = sum(1 for i in infos if i["version"] in ("2", "3"))
    first = next((i for i in infos if i["version"]), {})
    manifest_versions = sorted({m["version"] for m in loaded})
    references = [m["referencesService"] for m in loaded if m["referencesService"] is not None]

    # Where the manifests name other image services than the records, probe the first such
    # service once: it shows whether the images are reachable through the manifest instead.
    manifest_service = None
    candidate = next((m["firstService"] for m in loaded if m["firstService"] and not m["referencesService"]), None)
    if candidate:
        info, derivative = _probe_service(service_base(candidate), fetcher, True, track)
        manifest_service = {
            "service": candidate,
            "imageApi": info["version"] if info["version"] in ("2", "3") else None,
            "working": info["version"] in ("2", "3") and bool(derivative and derivative["ok"]),
            "level": info.get("level"),
            "cors": info.get("cors"),
            "info": info,
            "image": derivative,
        }
    return {
        "records": len(rows),
        "recordsWithManifest": sum(1 for r in rows if r["manifest"]),
        "imageApi": versions[0] if len(versions) == 1 else None,
        "working": (bool(infos) and info_ok == len(infos) and bool(image and image["ok"])) if kind == "service" else None,
        "infoOk": f"{info_ok}/{len(infos)}",
        "level": first.get("level"),
        "maxWidth": first.get("maxWidth"),
        "maxHeight": first.get("maxHeight"),
        "maxArea": first.get("maxArea"),
        "sizes": first.get("sizes"),
        "tiles": first.get("tiles"),
        "infoIdMatches": first.get("idMatches"),
        "cors": first.get("cors"),
        "image": image,
        "manifestVersion": manifest_versions[0] if len(manifest_versions) == 1 else (manifest_versions or None),
        # A majority, not all: one probe that failed to load does not judge a provider's manifests.
        "manifestOk": 2 * len(loaded) > len(manifests) if manifests else None,
        "manifestLoaded": f"{len(loaded)}/{len(manifests)}" if manifests else None,
        "manifestReferencesService": all(references) if references else None,
        "manifestService": manifest_service,
        "probes": probes,
        "failures": [f for f in track["failures"] if f],
        "date": max((d for d in track["dates"] if d), default=None),
    }


def build_table(rows: list[dict], fetcher: Fetcher, source: str) -> dict:
    """The services table: entries keyed by URL pattern, groups per provider inside."""
    services: dict[str, dict] = {}
    manifest_only: dict[str, dict] = {}
    for (provider, kind, _host), members in group_records(rows).items():
        urls = [m["service"] if kind == "service" else m["manifest"] for m in members]
        pattern = url_pattern(sorted(urls))
        group = {"provider": provider, "pattern": pattern} | probe_group(members, kind, fetcher)
        target = services if kind == "service" else manifest_only
        target.setdefault(pattern, []).append(group)
    return {
        "source": source,
        "rule": (
            "A record's kp:iiifService maps to the entry whose pattern is its longest prefix (pipeline.iiif_probe.lookup); "
            "working means every probed info.json answered 200 with Image API 2 or 3 and the probed derivative "
            "answered 200 with an image content type; manifestOk means a majority of the probed manifests loaded. "
            "The table describes endpoints only; whether an image "
            "may be shown follows knowledge/plan.md."
        ),
        "services": {pattern: _merge(pattern, groups) for pattern, groups in sorted(services.items())},
        "manifestOnly": {pattern: _merge(pattern, groups) for pattern, groups in sorted(manifest_only.items())},
    }


def _merge(pattern: str, groups: list[dict]) -> dict:
    """One entry per pattern; providers sharing a server (ACDH's loris) keep their own group."""
    apis = {g["imageApi"] for g in groups}
    workings = {g["working"] for g in groups}
    manifest_oks = [g["manifestOk"] for g in groups if g["manifestOk"] is not None]
    manifest_versions = {g["manifestVersion"] for g in groups if isinstance(g["manifestVersion"], str)}
    fallback = next((g["manifestService"] for g in groups if g["manifestService"]), None)
    return {
        "pattern": pattern,
        "providers": [g["provider"] for g in groups],
        "records": sum(g["records"] for g in groups),
        "imageApi": apis.pop() if len(apis) == 1 else None,
        "working": workings.pop() if len(workings) == 1 else False,
        "level": groups[0]["level"],
        "maxWidth": groups[0]["maxWidth"],
        "cors": groups[0]["cors"],
        "manifestVersion": manifest_versions.pop() if len(manifest_versions) == 1 else None,
        "manifestOk": all(manifest_oks) if manifest_oks else None,
        "manifestService": fallback and {k: fallback[k] for k in ("service", "imageApi", "working", "level", "cors")},
        "probed": sorted(
            {p[k]["url"] for g in groups for p in g["probes"] for k in ("info", "manifest") if k in p}
            | {g["image"]["url"] for g in groups if g["image"]}
            | {
                g["manifestService"][k]["url"]
                for g in groups
                if g["manifestService"]
                for k in ("info", "image")
                if g["manifestService"][k]
            }
        ),
        "date": max((g["date"] for g in groups if g["date"]), default=None),
        "groups": groups,
    }


def lookup(table: dict, url: str, section: str = "services") -> dict | None:
    """The entry of a section (`services` or `manifestOnly`) whose pattern is the longest prefix of url."""
    best = None
    for pattern, entry in table[section].items():
        if url.startswith(pattern) and (best is None or len(pattern) > len(best["pattern"])):
            best = entry
    return best


def provider_view(entry: dict, provider: str) -> dict:
    """The probed group of one provider within an entry (`kp:collection/<slug>`), else the entry itself.

    Providers sharing a pattern differ in their manifests (loris.acdh: Mahler's
    load, ACDH's time out), so a record is judged by its own provider's group.
    """
    return next((g for g in entry["groups"] if g["provider"] == provider), entry)


def _cell(value: object) -> str:
    if value is None:
        return "–"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def render_report(table: dict, names: dict[str, str], cached: int) -> str:
    lines = [
        "# IIIF endpoint probe (IIIF-01)",
        "",
        (
            f"Source: `{table['source']}`. Probes per institution and URL pattern, {PROBES} records each "
            f"(first by sha256 of the record id); {cached} cached responses under `data/spacetime/iiif/cache/`. "
            "Endpoints only; whether an image is shown follows knowledge/plan.md."
        ),
        "",
        (
            "| Institution | Pattern | Records | info.json ok | Derivative | Working | Image API | Level | maxWidth | CORS "
            "| Manifest (loaded) | Manifest names record service | Manifest's own service |"
        ),
        "|---|---|---:|---|---|---|---|---|---|---|---|---|---|",
    ]
    failures = []
    for section in ("services", "manifestOnly"):
        for entry in table[section].values():
            for g in entry["groups"]:
                image = g["image"]
                derivative = f"{image['status']} {image['contentType'] or ''}".strip() if image else "–"
                manifest = f"v{g['manifestVersion']}" if isinstance(g["manifestVersion"], str) else _cell(g["manifestVersion"])
                if g["manifestLoaded"]:
                    manifest = f"{manifest} ({g['manifestLoaded']})"
                own = g["manifestService"]
                own_cell = (
                    f"`{url_pattern([own['service']])}` v{own['imageApi']}, working {_cell(own['working'])}" if own else "–"
                )
                lines.append(
                    f"| {names.get(g['provider'], g['provider'])} | `{g['pattern']}` | {g['records']} | {g['infoOk'] if section == 'services' else '–'} "
                    f"| {derivative} | {_cell(g['working'])} | {_cell(g['imageApi'])} | {_cell(g['level'])} | {_cell(g['maxWidth'])} "
                    f"| {_cell(g['cors'])} | {manifest} | {_cell(g['manifestReferencesService'])} | {own_cell} |"
                )
                failures += [(names.get(g["provider"], g["provider"]), f) for f in g["failures"]]
    lines += ["", "## Failures", ""]
    if failures:
        lines += ["| Institution | URL | Status | Note |", "|---|---|---|---|"]
        lines += [f"| {name} | `{f['url']}` | {_cell(f['status'])} | {_cell(f['error'])} |" for name, f in failures]
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def collection_names(records: Path) -> dict[str, str]:
    return {f"kp:collection/{r['providerSlug']}": r["provider"] for r in read_jsonl(records)}


def run(records: Path = RECORDS, out: Path = IIIF_OUT, offline: bool = False, cache: Path | None = None) -> dict:
    fetcher = Fetcher(cache_root=cache or out / "cache", offline=offline)
    table = build_table(load_records(records), fetcher, display_path(records))
    write_json(out / "services.json", table)
    cached = len(list(fetcher.cache_root.glob("*.json"))) if fetcher.cache_root.exists() else 0
    write_atomic(out / "report.md", render_report(table, collection_names(records), cached))
    return {"sent": fetcher.sent, "stats": dict(sorted(fetcher.stats.items())), "patterns": len(table["services"])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--records", type=Path, default=RECORDS)
    parser.add_argument("--out", type=Path, default=IIIF_OUT)
    parser.add_argument("--offline", action="store_true", help="use only the frozen cache, send nothing")
    args = parser.parse_args()
    print(json.dumps(run(args.records, args.out, args.offline), indent=2))


if __name__ == "__main__":
    main()
