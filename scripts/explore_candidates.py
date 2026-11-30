"""Profile candidate Kulturpool providers for a Trust-focused vault.

For each provider, draws OPEN records from several pages spread across its result list, so the profile is not
bound to the first page, and reports field coverage, description length, time span, types and the most frequent
subjects. Subjects are also compared across providers, because shared subjects are where cross-collection
connections in the vault can start.

Usage: python scripts/explore_candidates.py "Provider A" "Provider B" ...
"""

import json
import statistics
import sys
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

API = "https://api.kulturpool.at/search/"
PER_PAGE = 100
PAGES = 4


def fetch(params):
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def values(doc, field):
    v = doc.get(field) or []
    return [str(x).strip() for x in (v if isinstance(v, list) else [v]) if str(x).strip()]


def year(ts):
    if ts is None:
        return None
    try:
        return datetime.fromtimestamp(0, timezone.utc).year + int(ts) // 31_556_952
    except (TypeError, ValueError, OverflowError):
        return None


def sample(provider):
    base = {"q": "*", "filter_by": f"edmRightsReusePolicy:=OPEN && dataProvider:=`{provider}`"}
    first = fetch({**base, "per_page": 1})
    found = first.get("found", 0)
    last_page = max(1, -(-found // PER_PAGE))
    pages = sorted({1 + i * (last_page - 1) // max(1, PAGES - 1) for i in range(PAGES)})
    docs = []
    for page in pages:
        docs += [h["document"] for h in fetch({**base, "per_page": PER_PAGE, "page": page}).get("hits", [])]
    return found, docs


def profile(provider, found, docs):
    n = len(docs)
    cover = {f: sum(bool(values(d, f)) for d in docs) * 100 // n for f in ("creator", "description", "subject")}
    lengths = sorted(len(" ".join(values(d, "description"))) for d in docs)
    years = [y for d in docs if (y := year(d.get("dateMin"))) is not None]
    centuries = Counter(f"{y // 100 + 1}th" for y in years)
    types = Counter(t for d in docs for t in values(d, "dcType"))
    subjects = Counter(s for d in docs for s in values(d, "subject"))
    preview = sum(bool(d.get("previewImage")) for d in docs) * 100 // n
    print(f"\n## {provider}  (OPEN records: {found}, sampled: {n})")
    print(f"creator {cover['creator']}%  description {cover['description']}%  subject {cover['subject']}%  preview {preview}%")
    if lengths:
        q = statistics.quantiles(lengths, n=4) if n > 3 else [0, 0, 0]
        print(f"description length quartiles: {q[0]:.0f} / {q[1]:.0f} / {q[2]:.0f}")
    print("centuries:", ", ".join(f"{c} {k}" for c, k in sorted(centuries.items(), key=lambda x: int(x[0][:-2]))))
    print("types:", "; ".join(f"{t} ({k})" for t, k in types.most_common(6)))
    print("subjects:", "; ".join(f"{s} ({k})" for s, k in subjects.most_common(12)))
    longest = max(docs, key=lambda d: len(" ".join(values(d, "description"))))
    print("longest description:", " ".join(values(longest, "description"))[:300].replace("\n", " "))
    return set(subjects)


def main(providers):
    subject_sets = {}
    for provider in providers:
        found, docs = sample(provider)
        if not docs:
            print(f"\n## {provider}: no OPEN records")
            continue
        subject_sets[provider] = profile(provider, found, docs)
    print("\n## Shared subjects between providers (sampled)")
    names = list(subject_sets)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            shared = subject_sets[a] & subject_sets[b]
            if shared:
                print(f"{a} x {b}: {len(shared)}: " + "; ".join(sorted(shared)[:10]))


if __name__ == "__main__":
    main(sys.argv[1:])
