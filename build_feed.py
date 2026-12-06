#!/usr/bin/env python3
"""Rebuild feed.xml from episodes.json.

Add an episode:  python3 build_feed.py add --title "..." --url "<mp4 url>" --description "..." [--date ISO8601]
Rebuild only:    python3 build_feed.py
Keeps the newest 14 episodes (HeyGen links expire after about 7 days).
"""
import json, sys, argparse, hashlib
from datetime import datetime, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

BASE = "https://cmw7684.github.io/the-daily-pause"
KEEP = 14

def load():
    try:
        with open("episodes.json") as f: return json.load(f)
    except FileNotFoundError: return []

def build(eps):
    eps = sorted(eps, key=lambda e: e["date"], reverse=True)[:KEEP]
    with open("episodes.json", "w") as f: json.dump(eps, f, indent=2)
    items = []
    for e in eps:
        d = datetime.fromisoformat(e["date"])
        items.append(f"""    <item>
      <title>{escape(e['title'])}</title>
      <description>{escape(e.get('description',''))}</description>
      <itunes:summary>{escape(e.get('description',''))}</itunes:summary>
      <pubDate>{format_datetime(d)}</pubDate>
      <guid isPermaLink="false">{escape(e['guid'])}</guid>
      <enclosure url="{escape(e['url'], {'"': '&quot;'})}" length="{e.get('length', 30000000)}" type="video/mp4"/>
      <itunes:explicit>false</itunes:explicit>
      <itunes:episodeType>full</itunes:episodeType>
    </item>""")
    now = format_datetime(datetime.now(timezone.utc))
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>The Weeks Pause</title>
    <link>{BASE}/</link>
    <atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>A calm, seven-minute daily pause: one everyday theme, a fresh perspective and a simple practice for the day.</description>
    <language>en-gb</language>
    <lastBuildDate>{now}</lastBuildDate>
    <itunes:author>The Weeks Pause</itunes:author>
    <itunes:image href="{BASE}/cover-weeks-pause.jpg"/>
    <image><url>{BASE}/cover-weeks-pause.jpg</url><title>The Weeks Pause</title><link>{BASE}/</link></image>
    <itunes:category text="Health &amp; Fitness"><itunes:category text="Mental Health"/></itunes:category>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
{chr(10).join(items)}
  </channel>
</rss>
"""
    with open("feed.xml", "w") as f: f.write(xml)
    print(f"feed.xml written with {len(eps)} episode(s)")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("add")
    a.add_argument("--title", required=True); a.add_argument("--url", required=True)
    a.add_argument("--description", default=""); a.add_argument("--date")
    args = p.parse_args()
    eps = load()
    if args.cmd == "add":
        date = args.date or datetime.now(timezone.utc).isoformat()
        guid = "pause-" + hashlib.sha1((args.title + date).encode()).hexdigest()[:16]
        eps = [e for e in eps if e["title"] != args.title]
        eps.append({"guid": guid, "title": args.title, "date": date, "url": args.url, "description": args.description})
    build(eps)
