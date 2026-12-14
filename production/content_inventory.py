"""İçerik stoku: mükerrer engelleme, dürüst puanlama, stok açığı planı, güvenli kuyruk birleştirme.

Trend verisi yalnızca kaynağı ve ölçüm zamanı olan kayıtlardan okunur; yoksa trend bileşeni 0 ve
'trend_status: unmeasured' yazılır (tahmin asla ölçüm gibi sunulmaz).
"""
import argparse, difflib, json, re, sys
from datetime import datetime, timezone
from quality_policy import save_json

STATUS_ORDER = ["idea", "researched", "scripted", "rendered", "qa_passed", "scheduled", "published"]
USABLE = {"researched", "scripted", "rendered", "qa_passed"}
TARGETS = {"weekly_shorts": 21, "weekly_long": 3, "min_stock": 9}
TREND_SOURCES = {"vidiq", "youtube_analytics", "manual_verified"}


def rank(status):
    return STATUS_ORDER.index(status) if status in STATUS_ORDER else -1


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.casefold()).strip("-")


def similar(a, b):
    sa, sb = slugify(a), slugify(b)
    ta, tb = set(sa.split("-")), set(sb.split("-"))
    jac = len(ta & tb) / max(len(ta | tb), 1)
    return max(difflib.SequenceMatcher(None, sa, sb).ratio(), jac)


def is_duplicate(title, existing_titles, threshold=0.82):
    return any(similar(title, t) >= threshold for t in existing_titles)


def score_topic(item, recent_categories=()):
    r = item.get("research") or {}
    cov = min(max(float(r.get("coverage", 0)), 0.0), 1.0)
    tr = item.get("trend")
    measured = bool(tr and tr.get("source") in TREND_SOURCES and tr.get("measured_at") and isinstance(tr.get("score_0_100"), (int, float)))
    trend = (tr["score_0_100"] / 100.0 * 30) if measured else 0.0
    base = cov * 50 + trend + 10 * (1 if r.get("sources", 0) >= 2 else 0)
    if cov < 0.5:
        base *= 0.5  # düşük araştırma kapsamı cezası
    if item.get("category") in recent_categories:
        base -= 5
    return {"score": round(max(base, 0), 2), "trend_status": "measured" if measured else "unmeasured",
            "research_penalty": cov < 0.5}


def stock(items):
    return sum(1 for i in items if i.get("status") in USABLE)


def ingest_candidates(items, candidates, now=None):
    """Mevcut + yayınlanmış başlıklarla çakışmayan adayları 'idea' olarak ekler (silmez)."""
    now = (now or datetime.now(timezone.utc)).isoformat()
    titles = [i["title"] for i in items]
    out, added = list(items), []
    for c in candidates:
        if is_duplicate(c["title"], titles):
            continue
        item = {"id": slugify(c["title"]), "title": c["title"], "slug": slugify(c["title"]), "format": c.get("format", "short"),
                "category": c.get("category"), "status": "idea", "created_at": now, "updated_at": now}
        out.append(item); titles.append(c["title"]); added.append(item["id"])
    return out, added


def plan_replenishment(items, targets=TARGETS):
    stk = stock(items)
    by_fmt = lambda f: sum(1 for i in items if i.get("format") == f and i.get("status") in USABLE | {"scheduled"})
    need_s, need_l = max(0, targets["weekly_shorts"] - by_fmt("short")), max(0, targets["weekly_long"] - by_fmt("long"))
    short_gap = max(0, targets["min_stock"] - stk)
    recent = [i.get("category") for i in items if i.get("status") in ("scheduled", "published")][-5:]
    ideas = [i for i in items if i.get("status") == "idea"]
    ranked = sorted(ideas, key=lambda i: -score_topic(i, recent)["score"])
    promote_n = max(short_gap, 0)
    return {"stock": stk, "stock_shortfall": short_gap, "needed_shorts_this_week": need_s, "needed_long_this_week": need_l,
            "promote_ids": [i["id"] for i in ranked[:promote_n]], "ideas_available": len(ideas),
            "blocked_reason": "fikir havuzu yetersiz; ingest_candidates ile aday ekleyin" if len(ideas) < promote_n else None}


def merge_queue(local, remote):
    """Eşzamanlı Git düzenlemelerinde kayıt kaybetmez: id birleşimi, ileri durum kazanır, geri gitmez."""
    merged = {}
    for item in list(remote) + list(local):
        cur = merged.get(item["id"])
        if cur is None:
            merged[item["id"]] = dict(item); continue
        a, b = (cur, item) if (rank(cur.get("status")), cur.get("updated_at", "")) >= (rank(item.get("status")), item.get("updated_at", "")) else (item, cur)
        w = dict(a)
        for k in ("youtube_video_id", "published_at"):
            w[k] = a.get(k) or b.get(k)
            if w[k] is None:
                w.pop(k)
        merged[item["id"]] = w
    return sorted(merged.values(), key=lambda i: i["id"])


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--queue", required=True); p.add_argument("--catalog"); p.add_argument("--apply", action="store_true")
    a = p.parse_args(argv)
    items = json.load(open(a.queue, encoding="utf-8")) if a.queue and __import__("os").path.exists(a.queue) else []
    if a.catalog:
        cat = json.load(open(a.catalog, encoding="utf-8"))
        cands = [dict(t, category=c["name"]) for c in cat["categories"] for t in c["topics"]]
        items, added = ingest_candidates(items, cands)
        print(f"eklenen aday: {len(added)}")
    print(json.dumps(plan_replenishment(items), ensure_ascii=False, indent=2))
    if a.apply:
        save_json(items, a.queue)
    return 0


if __name__ == "__main__":
    sys.exit(main())
