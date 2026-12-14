"""X (Twitter) activity per token, strictly between launch and decision time (no lookahead).

For each candidate token we search its contract address on X with since_time/until_time bounds
(launch -> decision time) via twitterapi.io and aggregate:
  x_posts, x_authors, x_max_followers, x_sum_followers, x_likes, x_views,
  x_first_post_delay_s (launch -> first mention), x_kol_posts (authors with >= 10k followers)

Raw responses are cached on disk, so re-runs never pay twice. Only tokens passing a cheap
on-chain pre-filter are queried to control cost.

Env: TWITTERAPI_KEY (kept outside the repo).
Usage:
  python research/social.py --db research.duckdb --minutes 15 --where "uniq_buyers >= 20" --limit 2000
"""
import argparse
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime

import duckdb

API = "https://api.twitterapi.io/twitter/tweet/advanced_search"
CACHE = os.environ.get("SOCIAL_CACHE", os.path.expanduser("~/data/x_cache"))
KOL_FOLLOWERS = 10_000


def search(key: str, query: str, max_pages: int, min_interval: float):
    os.makedirs(CACHE, exist_ok=True)
    tweets, cursor = [], ""
    for page in range(max_pages):
        fp = os.path.join(CACHE, hashlib.sha1(f"{query}|{cursor}".encode()).hexdigest() + ".json")
        if os.path.exists(fp):
            d = json.load(open(fp))
        else:
            qs = urllib.parse.urlencode({"query": query, "queryType": "Latest", "cursor": cursor})
            req = urllib.request.Request(f"{API}?{qs}", headers={"x-api-key": key})
            for attempt in range(5):
                try:
                    d = json.load(urllib.request.urlopen(req, timeout=40))
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 429:
                        time.sleep(min_interval * (attempt + 2)); continue
                    raise
            else:
                raise RuntimeError("rate limited repeatedly")
            json.dump(d, open(fp, "w"))
            time.sleep(min_interval)
        tweets += d.get("tweets") or []
        if not d.get("has_next_page"):
            break
        cursor = d.get("next_cursor") or ""
    return tweets


def parse_ts(s):  # 'Fri Apr 24 06:02:17 +0000 2026'
    return datetime.strptime(s, "%a %b %d %H:%M:%S %z %Y").timestamp()


def aggregate(tweets, launch_epoch):
    seen, authors = set(), {}
    posts = likes = views = kol = 0
    first = None
    for t in tweets:
        if t["id"] in seen:
            continue
        seen.add(t["id"])
        a = t.get("author") or {}
        f = a.get("followers") or 0
        authors[a.get("userName")] = f
        posts += 1
        likes += t.get("likeCount") or 0
        views += t.get("viewCount") or 0
        kol += f >= KOL_FOLLOWERS
        ts = parse_ts(t["createdAt"])
        first = ts if first is None else min(first, ts)
    return dict(x_posts=posts, x_authors=len(authors), x_max_followers=max(authors.values(), default=0),
                x_sum_followers=sum(authors.values()), x_likes=likes, x_views=views, x_kol_posts=kol,
                x_first_post_delay_s=(first - launch_epoch) if first else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="research.duckdb")
    ap.add_argument("--minutes", type=int, default=15)
    ap.add_argument("--where", default="uniq_buyers >= 20", help="cheap on-chain pre-filter")
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--max-pages", type=int, default=3)
    ap.add_argument("--min-interval", type=float, default=0.06, help="seconds between paid calls (free tier: 5.1)")
    a = ap.parse_args()
    key = os.environ["TWITTERAPI_KEY"]
    con = duckdb.connect(a.db)
    W = a.minutes
    rows = con.execute(f"""select mint, epoch(created_ts)::bigint, epoch(dts)::bigint from feat_{W}m
                           where {a.where} order by random() limit {a.limit}""").fetchall()
    con.sql(f"""create table if not exists social_{W}m (mint varchar primary key, x_posts int, x_authors int,
        x_max_followers bigint, x_sum_followers bigint, x_likes bigint, x_views bigint, x_kol_posts int,
        x_first_post_delay_s double)""")
    done = {r[0] for r in con.sql(f"select mint from social_{W}m").fetchall()}
    for i, (mint, t0, t1) in enumerate(rows):
        if mint in done:
            continue
        tw = search(key, f"{mint} since_time:{t0} until_time:{t1}", a.max_pages, a.min_interval)
        # double-check bounds locally in case the provider rounds the window
        tw = [t for t in tw if t0 <= parse_ts(t["createdAt"]) <= t1]
        agg = aggregate(tw, t0)
        con.execute(f"insert or replace into social_{W}m values (?,?,?,?,?,?,?,?,?)", [mint, *agg.values()])
        if i % 50 == 0:
            print(i, mint, agg)
    print(con.sql(f"select count(*), avg(x_posts), avg((x_posts>0)::int) share_with_posts from social_{W}m").fetchall())


if __name__ == "__main__":
    main()
