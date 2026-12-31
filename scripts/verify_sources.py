"""Check that every knowledge-library URL resolves (HTTP 200). Writes data/knowledge/verification.json.
This only checks the LINK. A human still has to compare each paraphrase with its page.

    python scripts/verify_sources.py
"""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import _bootstrap  # noqa: F401
from _bootstrap import ROOT

corpus = json.loads((ROOT / "data" / "knowledge" / "corpus.json").read_text(encoding="utf-8"))
results = []
for e in corpus["entries"]:
    req = urllib.request.Request(e["url"], headers={"User-Agent": "NalamSourceCheck/1.0 (student project; link check only)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            status = r.status
    except urllib.error.HTTPError as ex:
        status = ex.code
    except Exception as ex:  # network problems
        status = f"error: {type(ex).__name__}"
    results.append({"id": e["id"], "url": e["url"], "status": status})
    print(f"{str(status):>6}  {e['id']}")
    time.sleep(1.0)  # be polite
out = {"checked_at": datetime.now(timezone.utc).isoformat(), "results": results}
(ROOT / "data" / "knowledge" / "verification.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
bad = [r for r in results if r["status"] != 200]
print(f"\n{len(results) - len(bad)} of {len(results)} links returned 200.")
if bad:
    print("Fix or remove these entries before relying on them:", ", ".join(r["id"] for r in bad))
