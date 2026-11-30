"""Probe the public Kulturpool API and record how it behaves.

Runs a fixed, small set of requests against https://api.kulturpool.at (search v2 and legacy, the deep-paging
cap, CORS, object v2 and legacy, institutions, OAI-PMH, health) and the nightly export host, and writes every
observation with its request URL, status, selected headers, a body summary and a retrieval timestamp to
data/analysis/api_probe.json.
The figures in the API description are taken from that file.

Usage: python analysis/probe_api.py [--only <probe function name>]
"""

import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

API = "https://api.kulturpool.at"
EXPORT = "https://s3.kpool.at/nightly/records_export_full.tar.gz"
PAUSE = 1.0  # seconds between requests (CLAUDE.md, API load rule); a probe measures live behaviour, so it is not cached and a rerun needs the orchestrator's go
MAX_BODY = 1_000_000  # never read more than 1 MB of a body, so listings or exports cannot be downloaded by accident
OUT = Path("data/analysis/api_probe.json")
HEADERS = (
    "content-type",
    "content-length",
    "last-modified",
    "etag",
    "accept-ranges",
    "cache-control",
    "access-control-allow-origin",
    "retry-after",
    "x-ratelimit-limit",
    "x-ratelimit-remaining",
    "x-kulturpool-api-version",
    "deprecation",
    "sunset",
    "link",
    "location",
    "server",
)
OAI_NS = {"oai": "http://www.openarchives.org/OAI/2.0/"}
GRAZ = "`Graz Museum`"

requests_made = 0


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def fetch(url, method="GET", accept=None, cap=MAX_BODY, origin=None):
    """One request with pause; returns status, selected headers, raw body (capped) and timing."""
    global requests_made
    time.sleep(PAUSE)
    requests_made += 1
    req = urllib.request.Request(
        url, method=method, headers={"User-Agent": "crash-hacking-26 api probe"}
    )
    if accept:
        req.add_header("Accept", accept)
    if origin:
        req.add_header("Origin", origin)
    started = time.monotonic()
    try:
        response = urllib.request.urlopen(req, timeout=120)
    except urllib.error.HTTPError as err:
        response = err
    body = response.read(cap) if method != "HEAD" else b""
    headers = {k.lower(): v for k, v in response.headers.items()}
    return {
        "url": url,
        "method": method,
        "accept": accept,
        "retrieved": now(),
        "status": response.status if hasattr(response, "status") else response.code,
        "elapsed_ms": round((time.monotonic() - started) * 1000),
        "headers": {k: headers[k] for k in HEADERS if k in headers},
        "_body": body,
    }


def search(params, path="/v2/search"):
    obs = fetch(f"{API}{path}?" + urllib.parse.urlencode(params))
    obs["params"] = params
    try:
        data = json.loads(obs.pop("_body"))
    except ValueError:
        return obs, None
    if obs["status"] != 200:
        obs["error_body"] = data
        return obs, None
    obs["summary"] = {
        "top_level_keys": sorted(data),
        "found": data.get("found"),
        "out_of": data.get("out_of"),
        "page": data.get("page"),
        "search_time_ms": data.get("search_time_ms"),
        "hits": len(data.get("hits", [])),
        "search_cutoff": data.get("search_cutoff"),
        "request_params": data.get("request_params"),
    }
    return obs, data


def facets(data):
    return {
        f["field_name"]: {c["value"]: c["count"] for c in f["counts"]}
        for f in data.get("facet_counts", [])
    }


def ids(data, key="uuid"):
    return [h["document"].get(key) for h in data.get("hits", [])]


def utc(seconds):
    """Decode Unix seconds to a proleptic Gregorian UTC timestamp with astronomical year numbering (0 = 1 BC).

    datetime cannot represent years before 1 and fromtimestamp rejects negative values on Windows, so the
    civil date is computed directly (days-from-civil inverse, H. Hinnant's algorithm).
    """
    days, rest = divmod(seconds, 86400)
    z = days + 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + 3 if mp < 10 else mp - 9
    year = yoe + era * 400 + (month <= 2)
    sign = "-" if year < 0 else ""
    return f"{sign}{abs(year):04d}-{month:02d}-{day:02d}T{rest // 3600:02d}:{rest % 3600 // 60:02d}:{rest % 60:02d}Z"


def redecode(node):
    # Recompute the *_utc companions everywhere, so the output never holds values from an older decoder
    if isinstance(node, dict):
        for k in ("dateMin", "dateMax"):
            if isinstance(node.get(k), int) and k + "_utc" in node:
                node[k + "_utc"] = utc(node[k])
        for v in node.values():
            redecode(v)
    elif isinstance(node, list):
        for v in node:
            redecode(v)


def date_row(doc):
    row = {
        k: doc.get(k) for k in ("uuid", "dataProvider", "date", "dateMin", "dateMax")
    }
    for k in ("dateMin", "dateMax"):
        if isinstance(doc.get(k), int):
            row[k + "_utc"] = utc(doc[k])
    return row


def probe_search(report):
    s = report["search_v2"] = {}

    obs, data = search(
        {
            "q": "*",
            "per_page": 1,
            "facet_by": "edmRightsReusePolicy,edmRightsName,edmType",
            "max_facet_values": 100,
        }
    )
    obs["facets"] = facets(data)
    obs["first_hit_keys"] = sorted(data["hits"][0]["document"]) if data["hits"] else []
    s["holding_facets"] = obs

    obs, data = search(
        {
            "q": "*",
            "per_page": 1,
            "filter_by": "edmRightsReusePolicy:=OPEN",
            "facet_by": "dataProvider,edmRightsName,edmType",
            "max_facet_values": 1000,
        }
    )
    obs["facets"] = facets(data)
    obs["open_provider_count"] = len(obs["facets"].get("dataProvider", {}))
    s["open_facets"] = obs

    limits = s["per_page_limits"] = {}
    for n in (0, 251):
        obs, _ = search({"q": "*", "per_page": n, "include_fields": "uuid"})
        limits[str(n)] = obs

    # Graz Museum OPEN has a few hundred records, so pages 2 and 3 show the end of a result list
    paging = s["paging"] = {}
    flt = f"edmRightsReusePolicy:=OPEN && dataProvider:={GRAZ}"
    for page in (2, 3):
        obs, data = search(
            {
                "q": "*",
                "filter_by": flt,
                "per_page": 250,
                "page": page,
                "include_fields": "uuid",
            }
        )
        paging[f"graz_open_page_{page}"] = obs
    total = s["holding_facets"]["summary"]["found"] or 0
    last_page = -(-total // 250)
    for label, page in (("deep_page_10000", 10000), ("past_end", last_page + 5)):
        obs, data = search(
            {"q": "*", "per_page": 250, "page": page, "include_fields": "uuid"}
        )
        obs["requested_offset"] = (page - 1) * 250
        paging[label] = obs

    # Unordered paging: the same page twice, bypassing the Typesense cache, to see whether the order is stable
    stable = s["unordered_stability"] = {}
    runs = []
    for i in (1, 2):
        obs, data = search(
            {
                "q": "*",
                "filter_by": "edmRightsReusePolicy:=OPEN",
                "per_page": 100,
                "page": 400,
                "include_fields": "uuid",
                "use_cache": "false",
            }
        )
        runs.append(ids(data) if data else [])
        stable[f"run_{i}"] = obs
    stable["identical_order"] = runs[0] == runs[1]
    stable["same_set"] = set(runs[0]) == set(runs[1])
    stable["sample_ids"] = runs[0][:5]

    sort = s["sort"] = {}
    obs, data = search(
        {
            "q": "*",
            "filter_by": "edmRightsReusePolicy:=OPEN && dateMin:>=-99999999999",
            "sort_by": "dateMin:asc",
            "per_page": 3,
            "include_fields": "uuid,dataProvider,date,dateMin,dateMax",
        }
    )
    obs["rows"] = [date_row(h["document"]) for h in data["hits"]] if data else None
    sort["dateMin_asc"] = obs
    obs, data = search(
        {
            "q": "*",
            "filter_by": f"dataProvider:={GRAZ}",
            "sort_by": "titleKey:asc",
            "per_page": 3,
            "include_fields": "uuid,title",
        }
    )
    obs["titles"] = [h["document"].get("title") for h in data["hits"]] if data else None
    sort["titleKey_asc"] = obs
    obs, _ = search({"q": "*", "sort_by": "nosuchfield:asc", "per_page": 1})
    sort["unknown_field"] = obs

    flt_tests = s["filter_syntax"] = {}
    cases = {
        "backtick_value": f"dataProvider:={GRAZ}",
        "double_quote_value": 'dataProvider:="Graz Museum"',
        "list_or": "dataProvider:=[Albertina,Belvedere]",
        "pipe_or": "dataProvider:=Albertina || dataProvider:=Belvedere",
        "range_dateMin": f"dataProvider:={GRAZ} && dateMin:[-2840140800..-2524608000]",
        "malformed": "dataProvider:=(Graz",
        "unknown_field": "nosuchfield:=x",
    }
    for label, expr in cases.items():
        obs, _ = search(
            {"q": "*", "filter_by": expr, "per_page": 1, "include_fields": "uuid"}
        )
        flt_tests[label] = obs
    obs, _ = search({"q": "*", "facet_by": "issued", "per_page": 1})
    flt_tests["unknown_facet"] = obs
    obs, _ = search({"per_page": 1})
    flt_tests["missing_q"] = obs


def probe_paging_cap(report):
    """Find where deep paging over the whole holding stops returning hits, by bisection over the page number."""
    cap = report["paging_cap"] = {"steps": []}

    def hits_at(page, per_page=250):
        # facet_by is switched off so that deep pages do not also compute the default facets
        obs, data = search(
            {
                "q": "*",
                "per_page": per_page,
                "page": page,
                "include_fields": "uuid",
                "facet_by": "",
            }
        )
        cap["steps"].append(obs)
        return obs["summary"]["hits"] if data else 0

    lo, hi = (
        740,
        10000,
    )  # page 739 of 250 is known to work, page 10000 is known to be empty
    for _ in range(7):
        mid = (lo + hi) // 2
        if hits_at(mid):
            lo = mid
        else:
            hi = mid
    cap["last_page_with_hits_at_250"] = lo
    cap["first_empty_page_at_250"] = hi
    cap["offset_bounds"] = [lo * 250, (hi - 1) * 250]
    # The same offset reached with per_page=1 tells whether the limit is on the offset or on the page number
    cap["per_page_1_at_last_good_offset"] = hits_at((lo - 1) * 250 + 1, per_page=1)
    cap["per_page_1_at_first_empty_offset"] = hits_at((hi - 1) * 250 + 1, per_page=1)


def probe_paging_cap_edge(report):
    """Test the round-number reading of the bisection: hits stop after offset 1,000,000 (page 4000 at 250)."""
    edge = report["paging_cap_edge"] = {}
    for page in (4000, 4001):
        obs, _ = search(
            {
                "q": "*",
                "per_page": 250,
                "page": page,
                "include_fields": "uuid",
                "facet_by": "",
            }
        )
        edge[f"page_{page}"] = obs


def probe_dates(report):
    d = report["date_convention"] = {"samples": {}}
    obs, data = search(
        {
            "q": "FOT-00083",
            "query_by": "identifier",
            "filter_by": f"dataProvider:={GRAZ}",
            "per_page": 1,
        }
    )
    doc = data["hits"][0]["document"] if data and data["hits"] else {}
    obs["document"] = doc
    obs["row"] = date_row(doc) if doc else None
    d["fot_00083_v2"] = obs
    for provider in ("Wien Museum", "Salzburg Museum", "Albertina"):
        obs, data = search(
            {
                "q": "*",
                "filter_by": f"dataProvider:=`{provider}` && dateMin:>=-99999999999",
                "per_page": 6,
                "include_fields": "uuid,dataProvider,date,dateMin,dateMax",
            }
        )
        obs["rows"] = [date_row(h["document"]) for h in data["hits"]] if data else None
        d["samples"][provider] = obs


def probe_legacy(report):
    obs, data = search(
        {"q": "*", "filter_by": f"dataProvider:={GRAZ}", "per_page": 1}, path="/search/"
    )
    obs["first_hit_keys"] = (
        sorted(data["hits"][0]["document"]) if data and data["hits"] else []
    )
    report["search_legacy"] = obs


def json_obs(url, accept=None, keep=False, cap=MAX_BODY):
    obs = fetch(url, accept=accept, cap=cap)
    body = obs.pop("_body")
    try:
        data = json.loads(body)
    except ValueError:
        obs["body_start"] = body[:500].decode("utf-8", "replace")
        return obs, None
    if obs["status"] != 200 or keep:
        obs["body"] = data
    return obs, data


def probe_object(report):
    uuid = report["date_convention"]["fot_00083_v2"]["document"]["uuid"]
    o = report["object"] = {}
    obs, data = json_obs(f"{API}/v2/object?id={uuid}")
    meta = (data or {}).get("metadata", {})
    obs["summary"] = {
        "top_level_keys": sorted(data or {}),
        "metadata_keys": sorted(meta),
        "aggregatedCHO_keys": sorted(meta.get("aggregatedCHO", {})),
        "context": meta.get("@context"),
    }
    o["v2_ok"] = obs
    o["v2_ld_json"], ld = json_obs(
        f"{API}/v2/object?id={uuid}", accept="application/ld+json"
    )
    o["v2_ld_json"]["identical_to_default"] = ld == data
    o["v2_missing_id"], _ = json_obs(f"{API}/v2/object")
    o["v2_unknown_id"], _ = json_obs(
        f"{API}/v2/object?id=00000000-0000-0000-0000-000000000000"
    )

    base = f"{API}/object/?institution=graz-museum-core&identifier=FOT-00083"
    legacy_ok, legacy = json_obs(
        base + "&version=" + urllib.parse.quote("2026-09-04T09:50:34+00:00")
    )
    legacy_ok["identical_metadata_to_v2"] = (legacy or {}).get("metadata") == meta
    o["legacy_ok"] = legacy_ok
    o["legacy_wrong_version"], _ = json_obs(
        base + "&version=" + urllib.parse.quote("2020-01-01T00:00:00+00:00")
    )
    o["legacy_missing_version"], _ = json_obs(base)

    ctx_obs, ctx = json_obs(meta.get("@context") or f"{API}/ns/v1/edm.json")
    inner = (ctx or {}).get("@context", {})
    ctx_obs["summary"] = {
        "prefixes": {
            k: v
            for k, v in inner.items()
            if isinstance(v, str) and v.startswith("http")
        },
        "terms": sorted(
            k
            for k, v in inner.items()
            if not (isinstance(v, str) and v.startswith("http"))
        ),
        "term_mappings": {
            k: (v.get("@id") if isinstance(v, dict) else v)
            for k, v in inner.items()
            if not (isinstance(v, str) and v.startswith("http"))
        },
    }
    o["context"] = ctx_obs


def probe_cors(report):
    # CORS headers are usually only sent when the request carries an Origin, which the other probes do not
    obs = fetch(
        f"{API}/v2/search?q=*&per_page=1&include_fields=uuid&facet_by=",
        origin="https://example.org",
    )
    obs.pop("_body")
    report["cors"] = obs


def probe_institutions(report):
    obs, data = json_obs(
        f"{API}/institutions", cap=5_000_000
    )  # documented as about 0.5 MB
    items = (data or {}).get("data", [])
    obs["summary"] = {
        "count": len(items),
        "item_keys": sorted(items[0]) if items else [],
        "with_location": sum(1 for i in items if i.get("location")),
        "sample_ids": [i.get("id") for i in items[:5]],
        "graz_museum": next(
            (
                {
                    k: i.get(k)
                    for k in ("id", "legal_name", "location", "provider_names")
                }
                for i in items
                if i.get("id") == "graz-museum"
            ),
            None,
        ),
    }
    report["institutions"] = obs


def oai(params):
    obs = fetch(f"{API}/oai?" + urllib.parse.urlencode(params))
    body = obs.pop("_body")
    obs["params"] = params
    obs["body_start"] = body[:1500].decode("utf-8", "replace")
    try:
        return obs, ET.fromstring(body)
    except ET.ParseError as err:
        obs["parse_error"] = str(err)
        return obs, None


def text(root, path):
    el = root.find(path, OAI_NS) if root is not None else None
    return el.text.strip() if el is not None and el.text else None


def token(root):
    el = root.find(".//oai:resumptionToken", OAI_NS) if root is not None else None
    if el is None:
        return None
    raw = (el.text or "").strip()
    return {"text": raw, "decoded": decode_token(raw) if raw else None, **el.attrib}


def decode_token(tok):
    # The tokens seen so far are base64-encoded JSON; recording the decoded form shows how paging works
    try:
        return json.loads(base64.b64decode(tok))
    except ValueError:
        return None


def probe_oai(report):
    r = report["oai_pmh"] = {}
    obs, root = oai({"verb": "Identify"})
    obs["fields"] = {
        k: text(root, f".//oai:{k}")
        for k in (
            "repositoryName",
            "baseURL",
            "protocolVersion",
            "earliestDatestamp",
            "deletedRecord",
            "granularity",
        )
    }
    r["identify"] = obs
    obs, root = oai({"verb": "ListMetadataFormats"})
    obs["prefixes"] = (
        [e.text for e in root.findall(".//oai:metadataPrefix", OAI_NS)]
        if root is not None
        else None
    )
    r["list_metadata_formats"] = obs
    obs, root = oai({"verb": "ListSets"})
    sets = root.findall(".//oai:set", OAI_NS) if root is not None else []
    obs["sets_on_first_page"] = len(sets)
    obs["sets"] = [
        {"spec": text(s, "oai:setSpec"), "name": text(s, "oai:setName")} for s in sets
    ]
    obs["resumption_token"] = token(root)
    r["list_sets"] = obs
    spec = next(
        (s["spec"] for s in obs["sets"] if s["spec"] and "graz" in s["spec"]), None
    )
    params = {"verb": "ListIdentifiers", "metadataPrefix": "edm"}
    if spec:
        params["set"] = spec
    obs, root = oai(params)
    headers = root.findall(".//oai:header", OAI_NS) if root is not None else []
    obs["headers_on_page"] = len(headers)
    obs["first_headers"] = [
        {
            "identifier": text(h, "oai:identifier"),
            "datestamp": text(h, "oai:datestamp"),
            "setSpec": text(h, "oai:setSpec"),
        }
        for h in headers[:3]
    ]
    obs["error"] = text(root, ".//oai:error")
    obs["resumption_token"] = token(root)
    r["list_identifiers"] = obs
    tok = obs["resumption_token"]
    if tok and tok["text"]:
        obs, root = oai({"verb": "ListIdentifiers", "resumptionToken": tok["text"]})
        obs["headers_on_page"] = (
            len(root.findall(".//oai:header", OAI_NS)) if root is not None else None
        )
        obs["resumption_token"] = token(root)
        r["list_identifiers_page_2"] = obs


def probe_export(report):
    e = report["export"] = {}
    obs = fetch(EXPORT, method="HEAD")
    obs.pop("_body")
    e["head"] = obs
    # Only listings are requested here; the body is capped at MAX_BODY in fetch()
    obs = fetch("https://s3.kpool.at/nightly/")
    body = obs.pop("_body")
    obs["body_bytes_read"] = len(body)
    obs["body_start"] = body[:3000].decode("utf-8", "replace")
    e["nightly_dir"] = obs


STEPS = (
    probe_search,
    probe_paging_cap,
    probe_paging_cap_edge,
    probe_dates,
    probe_legacy,
    probe_object,
    probe_cors,
    probe_institutions,
    probe_oai,
    probe_export,
)


def main(argv):
    # --only <step> reruns one step and merges it into an existing output file, to keep the request count low
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    report = (
        json.loads(OUT.read_text(encoding="utf-8"))
        if only and OUT.exists()
        else {"api": API, "started": now()}
    )
    if not only:
        obs, _ = json_obs(f"{API}/health", keep=True)
        report["health"] = obs
    # A failing section is recorded and the run continues, so one surprise does not cost a full rerun
    for step in STEPS:
        if only and step.__name__ != only:
            continue
        try:
            step(report)
        except Exception as err:
            report.setdefault("errors", {})[step.__name__] = repr(err)
    redecode(report)
    report["finished"] = now()
    if only:
        report.setdefault("reruns", []).append(
            {
                "step": only,
                "finished": report["finished"],
                "requests_made": requests_made,
            }
        )
    else:
        report["requests_made"] = requests_made
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{requests_made} requests, written {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
