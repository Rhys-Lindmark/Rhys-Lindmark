"""Rewrite the block between <!-- recent:start --> and <!-- recent:end --> in README.md.

Three sources, all public, standard library only:
- newsletter posts: the Substack RSS feed
- new pages on ai.rhyslindmark.com: Auto DevRel's experiments.json (launch dates)
- the OSS bot's pull requests: public/prs.json in Rhys-Lindmark/oss-bonus-cycles

A source that fails to load is skipped, so one outage never blanks the block.
Run daily by .github/workflows/recent.yml; run it locally with `python3 scripts/update_recent.py`.
"""
import json
import pathlib
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

README = pathlib.Path(__file__).resolve().parent.parent / "README.md"
FEED = "https://rhyslindmark.substack.com/feed"
EXPERIMENTS = "https://raw.githubusercontent.com/Rhys-Lindmark/rhyslindmark-website/main/public/auto-devrel/experiments.json"
PRS = "https://raw.githubusercontent.com/Rhys-Lindmark/oss-bonus-cycles/main/public/prs.json"
N = 3  # items per list


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Rhys-Lindmark-profile-readme"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def posts():
    root = ET.fromstring(get(FEED))
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        date = parsedate_to_datetime(item.findtext("pubDate")).date().isoformat()
        out.append(f"- [{title}]({link}) · {date}")
    return out[:N]


def pages():
    exps = json.loads(get(EXPERIMENTS))["experiments"]
    exps = sorted((e for e in exps if e.get("status") != "killed"), key=lambda e: e["launched"], reverse=True)
    return [f"- [{e['title']}]({e['url']}) · {e['launched']}" for e in exps[:N]]


def prs():
    rows = sorted(json.loads(get(PRS))["prs"], key=lambda p: p.get("merged_at") or p["opened"], reverse=True)
    out = []
    for p in rows[:N]:
        state = f"merged {p['merged_at']}" if p["status"] == "merged" else f"{p['status']}, opened {p['opened']}"
        url = f"https://github.com/{p['repo']}/pull/{p['number']}"
        out.append(f"- **{p['repo']}** [#{p['number']}]({url}): {p['title']} · {state}")
    return out


def section(name, fn):
    try:
        items = fn()
    except Exception as e:  # keep the other sections if one source is down
        print(f"skipped {name}: {e}")
        return None
    return [f"**{name}**", "", *items, ""] if items else None


def main():
    text = README.read_text()
    start, end = "<!-- recent:start -->", "<!-- recent:end -->"
    old = re.search(re.escape(start) + r"\n(.*?)" + re.escape(end), text, re.S)
    if not old:
        raise SystemExit("recent markers not found in README.md")
    parts = [s for s in (
        section("Newsletter", posts),
        section("New on ai.rhyslindmark.com", pages),
        section("OSS bot pull requests", prs),
    ) if s]
    if not parts:
        print("every source failed; README left as is")
        return
    body = "\n".join(line for s in parts for line in s)
    README.write_text(text[: old.start(1)] + body + text[old.end(1):])


if __name__ == "__main__":
    main()
