"""X mentions between launch and the 5-minute snapshot for a random sample of active TRAIN tokens (w3, w4).
Threaded, cached, bounded by time on both sides and re-filtered locally. Writes /home/claude/data/social_5m.parquet."""
import os, json, hashlib, random, urllib.parse, urllib.request, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import duckdb, pandas as pd

KEY = os.environ["TWITTERAPI_KEY"]; CACHE = "/home/claude/data/x_cache"; os.makedirs(CACHE, exist_ok=True)
N = int(os.environ.get("N", 6000)); random.seed(7); rows = []
WINS = os.environ.get("WINS", "w3,w4").split(",")
for w in WINS:
    c = duckdb.connect(f"/home/claude/data/db/{w}.duckdb", read_only=True)
    r = c.sql("""select f.mint, epoch(f.created_ts)::bigint t0, epoch(f.dts)::bigint t1, '%s' w from feat_5m f
                 where f.uniq_buyers >= 30 and f.trades_last_min > 0 and not f.mayhem""" % w).fetchall()
    rows += random.sample(r, min(len(r), N // len(WINS)))

def ts(s): return datetime.strptime(s, "%a %b %d %H:%M:%S %z %Y").timestamp()
def fetch(row):
    mint, t0, t1, w = row
    q = f"{mint} since_time:{t0} until_time:{t1}"
    fp = os.path.join(CACHE, hashlib.sha1(q.encode()).hexdigest() + ".json")
    if os.path.exists(fp): d = json.load(open(fp))
    else:
        url = "https://api.twitterapi.io/twitter/tweet/advanced_search?" + urllib.parse.urlencode({"query": q, "queryType": "Latest"})
        for k in range(4):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"x-api-key": KEY}), timeout=40)); break
            except Exception as e:
                d = None; time.sleep(1 + k)
        if d is None: return dict(mint=mint, w=w, ok=False)
        json.dump(d, open(fp, "w"))
    tw = [t for t in (d.get("tweets") or []) if t0 <= ts(t["createdAt"]) <= t1]
    fol = [(t.get("author") or {}).get("followers") or 0 for t in tw]
    return dict(mint=mint, w=w, ok=True, x_posts=len(tw), x_authors=len({(t.get("author") or {}).get("userName") for t in tw}),
                x_max_followers=max(fol, default=0), x_kol=sum(f >= 10000 for f in fol), more=bool(d.get("has_next_page")))
with ThreadPoolExecutor(int(os.environ.get('THREADS', 8))) as ex: out = list(ex.map(fetch, rows))
d = pd.DataFrame(out); d.to_parquet(os.environ.get("OUT", "/home/claude/data/social_5m.parquet"))
print(len(d), "ok", d.ok.mean(), "with posts", (d.x_posts > 0).mean(), "mean posts", d.x_posts.mean())
