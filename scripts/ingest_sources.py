"""Maintainer helper: download each source page as plain text into data/knowledge/raw/ so a reviewer can
compare it with the paraphrase in corpus.json. Files in raw/ are for local review only (do not redistribute;
respect each site's terms and licence, and keep requests infrequent).

    python scripts/ingest_sources.py [entry-id ...]
"""
import json
import sys
import time
import urllib.request
from html.parser import HTMLParser

import _bootstrap  # noqa: F401
from _bootstrap import ROOT


class Text(HTMLParser):
    skip = {"script", "style", "nav", "footer", "header", "noscript", "svg"}

    def __init__(self):
        super().__init__()
        self.depth, self.out = 0, []

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in self.skip and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if not self.depth and data.strip():
            self.out.append(data.strip())


corpus = json.loads((ROOT / "data" / "knowledge" / "corpus.json").read_text(encoding="utf-8"))
wanted = set(sys.argv[1:])
raw = ROOT / "data" / "knowledge" / "raw"
raw.mkdir(exist_ok=True)
for e in corpus["entries"]:
    if wanted and e["id"] not in wanted:
        continue
    try:
        req = urllib.request.Request(e["url"], headers={"User-Agent": "NalamSourceReview/1.0 (student project)"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        p = Text()
        p.feed(html)
        (raw / f"{e['id']}.txt").write_text(f"SOURCE: {e['title']} | {e['organization']} | {e['url']}\n\n" + "\n".join(p.out), encoding="utf-8")
        print("saved", e["id"])
    except Exception as ex:
        print("FAILED", e["id"], type(ex).__name__)
    time.sleep(2.0)
print("\nNext: compare each file with the paraphrase, edit corpus.json if needed, then set last_checked_by_maintainer to 'NAME, YYYY-MM-DD'.")
