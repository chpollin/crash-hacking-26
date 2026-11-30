"""Sample Kulturpool objects per provider and measure how often descriptive fields are filled."""
import json
import sys
import urllib.parse
import urllib.request

API = "https://api.kulturpool.at/search/"
FIELDS = ["title", "creator", "description", "subject", "medium", "dcType"]


def fetch(params):
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def filled(doc, field):
    v = doc.get(field)
    if isinstance(v, list):
        return any(str(x).strip() for x in v)
    return bool(v and str(v).strip())


def main(rights_filter, providers):
    print(f"{'provider':45} n  " + " ".join(f"{f[:5]:>5}" for f in FIELDS) + "  date  desc_len  example title")
    for p in providers:
        d = fetch({"q": "*", "filter_by": f"{rights_filter} && dataProvider:=`{p}`", "per_page": 100, "page": 3})
        docs = [h["document"] for h in d.get("hits", [])]
        if not docs:
            print(p, "no hits")
            continue
        n = len(docs)
        shares = [sum(filled(x, f) for x in docs) * 100 // n for f in FIELDS]
        date = sum(1 for x in docs if x.get("dateMin") is not None) * 100 // n
        descs = [len(" ".join(x.get("description") or [])) for x in docs]
        med = sorted(descs)[n // 2]
        title = (docs[0].get("title") or [""])[0][:50]
        print(f"{p[:45]:45} {n:3} " + " ".join(f"{s:5}" for s in shares) + f" {date:5} {med:8}  {title}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
