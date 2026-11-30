"""2025 연계 데이터에서 날 유형별 시간대 곡선을 뽑고, 기관 홈페이지 공연 일정에 입혀
앞으로의 「붐비는 날 달력」(docs/index.html · docs/olpark.ics · docs/calendar.json)을 만든다.

- 2025 곡선: data/profiles.json (원자료가 있으면 다시 계산, 없으면 저장된 것을 쓴다)
- 공연 일정: 올림픽공원 홈페이지 일정안내(공개 데이터 「올림픽공원 공연정보」와 같은 내용)
"""
import collections
import datetime as dt
import json
import pathlib
import statistics as st
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PROFILES = ROOT / "data" / "profiles.json"
EVENT_URL = "https://www.ksponco.or.kr/olympicpark/eventInfo/eventInfoListTextAjax.es"
KST = dt.timezone(dt.timedelta(hours=9))
HOURS = list(range(6, 24))
WEEKS_AHEAD = 13

# 공연장별 관객 규모 가정(명). 2025 데이터의 공연관람객수 분포에 맞춰 잡은 어림값이다.
VENUES = [
    ("KSPO", 10500), ("체조", 10500), ("핸드볼", 5000), ("아레나", 5000), ("올림픽홀", 2700),
    ("우리금융", 1000), ("역도", 1000), ("K-아트", 1000), ("뮤즈", 250),
    ("잔디", 10000), ("옥외", 10000),
]
DEFAULT_VENUE = 3000

# 쉬는 날(주말 유형으로 계산). 달력 범위 안의 것만 적는다.
HOLIDAYS = {"2026-12-25": "성탄절", "2027-01-01": "신정", "2027-03-01": "삼일절"}

TYPES = {
    "wd0": {"label": "평소 평일", "note": "공연이 없거나 작은 날"},
    "wd1": {"label": "평일 · 중간 공연", "note": "예상 관객 5천~1만5천"},
    "wd2": {"label": "평일 · 큰 공연", "note": "예상 관객 1만5천 이상"},
    "we0": {"label": "보통 주말", "note": "예상 관객 1만5천 미만"},
    "we1": {"label": "주말 · 큰 공연", "note": "예상 관객 1만5천 이상"},
}


def day_type(weekend: bool, aud: float) -> str:
    if weekend:
        return "we1" if aud >= 15000 else "we0"
    if aud >= 15000:
        return "wd2"
    return "wd1" if aud >= 5000 else "wd0"


# ---------- 2025 곡선 ----------

def good_days():
    from load import rows
    days = collections.defaultdict(list)
    for r in rows():
        days[r["date"]].append(r)
    out, dropped = {}, collections.Counter()
    for d, v in days.items():
        if len(v) < 22:
            dropped["시간 행이 22개 미만"] += 1
        elif "2025-08-01" <= d <= "2025-09-30":
            dropped["8~9월(대수 규모가 다른 달과 끊김)"] += 1
        elif max(r["cars"] for r in v) < 1200:
            dropped["낮에도 대수가 오르지 않음"] += 1
        else:
            out[d] = v
    return out, dropped, len(days)


def summarize(v):
    d = dt.date.fromisoformat(v[0]["date"])
    weekend = d.weekday() >= 5
    aud = max(r["aud"] for r in v)
    by_h = {r["hour"]: r["cars"] for r in v}
    return {
        "date": v[0]["date"], "weekend": weekend, "aud": aud, "type": day_type(weekend, aud),
        "by_h": by_h, "peak": max(by_h.values()), "peak_h": max(by_h, key=by_h.get),
        "rain": sum(r["rain"] for r in v),
        "show": next((r["show"].replace("\n", " ") for r in v if r["show"]), ""),
        "focus": st.mean([by_h[h] for h in (range(13, 18) if weekend else range(17, 22)) if h in by_h]),
    }


def curve(days):
    h = collections.defaultdict(list)
    for x in days:
        for k, c in x["by_h"].items():
            h[k].append(c)
    return [round(st.median(h[k])) if h[k] else None for k in HOURS]


def build_profiles():
    good, dropped, n_all = good_days()
    S = [summarize(v) for v in good.values()]
    groups = collections.defaultdict(list)
    for x in S:
        groups[x["type"]].append(x)
    prof = {t: {"n": len(groups[t]), "curve": curve(groups[t]),
                "peak_median": round(st.median([x["peak"] for x in groups[t]]))} for t in TYPES}

    # 하루씩 빼고 맞혀 보기: 초점 시간대(평일 17~21시, 주말 13~17시) 평균 대수
    err_model, err_base = [], []
    for x in S:
        same = [y["focus"] for y in groups[x["type"]] if y is not x]
        fam = [y["focus"] for y in S if y is not x and y["weekend"] == x["weekend"]]
        if same:
            err_model.append(abs(st.median(same) - x["focus"]))
            err_base.append(abs(st.median(fam) - x["focus"]))
    show_days = [i for i, x in enumerate(S) if x["type"] in ("wd1", "wd2", "we1")]
    top = sorted(S, key=lambda x: -x["peak"])[:10]
    wk = [x for x in S if not x["weekend"]]
    we = [x for x in S if x["weekend"]]
    h19 = lambda x: x["by_h"].get(19)
    wd2_19 = sorted(h19(x) for x in groups["wd2"] if h19(x) is not None)
    fri0 = [h19(x) for x in groups["wd0"] if dt.date.fromisoformat(x["date"]).weekday() == 4 and h19(x) is not None]
    base_we = prof["we0"]["curve"]
    hot_we0 = sum(1 for x in groups["we0"]
                  if any(level(x["by_h"].get(h), b) == 2 for h, b in zip(HOURS, base_we)))
    out = {
        "hours": HOURS, "types": prof,
        "wd2_19": {"min": round(wd2_19[0]), "max": round(wd2_19[-1]), "n": len(wd2_19),
                   "all_friday": all(dt.date.fromisoformat(x["date"]).weekday() == 4 for x in groups["wd2"])},
        "fri_noshow_19": {"median": round(st.median(fri0)), "n": len(fri0)},
        "we0_hot": {"n": hot_we0, "of": len(groups["we0"])},
        "top_in_we0": sum(1 for x in top if x["type"] == "we0"),
        "days_all": n_all, "days_used": len(S), "dropped": dict(dropped),
        "backtest": {
            "n": len(err_model),
            "mae_model": round(st.mean(err_model)), "mae_base": round(st.mean(err_base)),
            "mae_model_showdays": round(st.mean([err_model[i] for i in show_days])),
            "mae_base_showdays": round(st.mean([err_base[i] for i in show_days])),
            "n_showdays": len(show_days),
        },
        "top": [{"date": x["date"], "peak": round(x["peak"]), "peak_h": x["peak_h"],
                 "aud": round(x["aud"]), "show": x["show"][:60]} for x in top],
        "rain": {
            "wd_rain": round(st.median([x["peak"] for x in wk if x["rain"] >= 5])),
            "wd_dry": round(st.median([x["peak"] for x in wk if x["rain"] < 1])),
            "we_rain": round(st.median([x["peak"] for x in we if x["rain"] >= 5])),
            "we_dry": round(st.median([x["peak"] for x in we if x["rain"] < 1])),
            "n_wd_rain": sum(1 for x in wk if x["rain"] >= 5), "n_we_rain": sum(1 for x in we if x["rain"] >= 5),
        },
        "peak_hour_weekend": collections.Counter(x["peak_h"] for x in we).most_common(3),
    }
    PROFILES.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ---------- 앞으로의 공연 ----------

def fetch_events(yms):
    seen = {}
    for ym in yms:
        req = urllib.request.Request(
            EVENT_URL, data=json.dumps({"nowYM": ym, "plcCd": ""}).encode(),
            headers={"Content-Type": "application/json;charset=UTF-8", "User-Agent": "olpark-calendar"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.loads(r.read().decode("utf-8"))
        for e in (body[0] if body and isinstance(body[0], list) else body):
            seen[e["evtSeq"]] = e
    return list(seen.values())


def venue_size(plc: str) -> int:
    for key, size in VENUES:
        if key in (plc or ""):
            return size
    return DEFAULT_VENUE


def level(v, base):
    """붐빔 = 평소보다 20% 넘게 많고 1,500대 이상. 매우 붐빔 = 그 가운데 2,500대 이상(평소 평일 낮 최고를 넘는 수준)."""
    if v is None or not base or v < 1500 or v / base < 1.2:
        return 0
    return 2 if v >= 2500 else 1


def build_calendar(prof, today):
    start = today - dt.timedelta(days=today.weekday())
    end = start + dt.timedelta(weeks=WEEKS_AHEAD) - dt.timedelta(days=1)
    yms, d = [], start.replace(day=1)
    while d <= end:
        yms.append(d.strftime("%Y%m"))
        d = (d.replace(day=28) + dt.timedelta(days=5)).replace(day=1)
    events = fetch_events(yms)
    days = []
    d = start
    while d <= end:
        iso = d.isoformat()
        shows = [e for e in events if e["beginDt"] <= iso <= e["endDt"]]
        aud = sum(venue_size(e["plc"]) for e in shows)
        weekend = d.weekday() >= 5 or iso in HOLIDAYS
        t = day_type(weekend, aud)
        cur = prof["types"][t]["curve"]
        base = prof["types"]["we0" if weekend else "wd0"]["curve"]
        lv = [level(c, b) for c, b in zip(cur, base)]
        busy = [h for h, x in zip(HOURS, lv) if x]
        hot = [h for h, x in zip(HOURS, lv) if x == 2]
        big_hall = any(venue_size(e["plc"]) >= 10000 for e in shows)
        days.append({
            "date": iso, "type": t, "aud": aud, "holiday": HOLIDAYS.get(iso, ""),
            "watch": bool(weekend and not max(lv) and big_hall),
            "level": max(lv), "busy": [busy[0], busy[-1] + 1] if busy else None,
            "hot": [hot[0], hot[-1] + 1] if hot else None, "lv": lv,
            "peak": max(c for c in cur if c is not None),
            "shows": [{"title": e["title"].strip(), "plc": (e["plc"] or "").strip(), "tm": (e.get("tm") or "").strip()[:60]}
                      for e in sorted(shows, key=lambda e: -venue_size(e["plc"]))],
        })
        d += dt.timedelta(days=1)
    return days


# ---------- 캘린더 파일 ----------

def fold(line: str) -> str:
    """RFC 5545: 75옥텟을 넘는 줄은 접는다."""
    out, cur = [], b""
    for ch in line:
        e = ch.encode("utf-8")
        if len(cur) + len(e) > (75 if not out else 74):
            out.append(cur.decode("utf-8"))
            cur = b""
        cur += e
    out.append(cur.decode("utf-8"))
    return "\r\n ".join(out)


VTIMEZONE = ["BEGIN:VTIMEZONE", "TZID:Asia/Seoul", "BEGIN:STANDARD", "DTSTART:19700101T000000",
             "TZOFFSETFROM:+0900", "TZOFFSETTO:+0900", "TZNAME:KST", "END:STANDARD", "END:VTIMEZONE"]


def esc_text(s: str) -> str:
    return s.replace("\\", "").replace(",", "\\,").replace(";", "\\;").replace("\n", " ")


def ics(days, stamp):
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//olpark-calendar//KO", "CALSCALE:GREGORIAN",
         "X-WR-CALNAME:올림픽공원 붐비는 날", "X-WR-TIMEZONE:Asia/Seoul",
         "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"] + VTIMEZONE
    for x in days:
        if not x["level"] and not x["watch"]:
            continue
        d = x["date"].replace("-", "")
        names = " / ".join(f'{s["title"]}({s["plc"]})' for s in x["shows"][:3])
        if x["level"]:
            a, b = x["busy"]
            summary = f"올림픽공원 주차 붐빔 {a}~{b}시" + (f" ({x['hot'][0]}~{x['hot'][1]}시 매우 붐빔)" if x["hot"] else "")
            desc = ("2025년 같은 유형의 날 기준으로 평소 그 시각보다 주차 대수가 20% 넘게 많은 시간대입니다. "
                    + ("매우 붐빔 시간에는 대중교통을 권합니다. " if x["hot"] else "여유 있게 출발하세요. ") + f"공연: {names}")
        else:
            a, b = 13, 18
            summary = "올림픽공원 큰 공연 있는 주말 — 오후에 붐빌 수 있음"
            desc = f"예상은 보통 주말 수준이지만 큰 공연장 공연이 있습니다. 2025년에는 이런 주말 가운데 일부가 매우 붐볐습니다. 공연: {names}"
        d2 = d if b < 24 else (dt.date.fromisoformat(x["date"]) + dt.timedelta(days=1)).strftime("%Y%m%d")
        L += ["BEGIN:VEVENT", f"UID:olpark-{d}@olpark-calendar", f"DTSTAMP:{stamp}",
              f"DTSTART;TZID=Asia/Seoul:{d}T{a:02d}0000", f"DTEND;TZID=Asia/Seoul:{d2}T{b % 24:02d}0000",
              f"SUMMARY:{esc_text(summary)}", f"DESCRIPTION:{esc_text(desc)}", "TRANSP:TRANSPARENT", "END:VEVENT"]
    L.append("END:VCALENDAR")
    return "\r\n".join(fold(x) for x in L) + "\r\n"


def main():
    if (ROOT / "data" / "raw" / "linked_2025.json").exists():
        prof = build_profiles()
    else:
        prof = json.loads(PROFILES.read_text(encoding="utf-8"))
    now = dt.datetime.now(KST)
    days = build_calendar(prof, now.date())
    pick = [["KSPO DOME", 10500], ["티켓링크 라이브 아레나(핸드볼경기장)", 5000], ["올림픽홀", 2700],
            ["우리금융아트홀", 1000], ["88잔디마당 · 옥외", 10000]]
    import courses as courses_mod
    data = {"built": now.strftime("%Y-%m-%d %H:%M"), "today": now.date().isoformat(), "venues": pick,
            "courses": courses_mod.load(now.date()),
            "types": TYPES, "profiles": prof, "days": days}
    DOCS.mkdir(exist_ok=True)
    (DOCS / "calendar.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (DOCS / "olpark.ics").write_text(ics(days, now.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")), encoding="utf-8")
    tpl = (ROOT / "scripts" / "template.html").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False)), encoding="utf-8")
    busy = [x for x in days if x["level"]]
    print("날", len(days), "· 붐비는 날", len(busy), "· 검증", prof["backtest"])
    for x in busy[:12]:
        print(" ", x["date"], x["type"], x["aud"], x["busy"], [s["title"][:18] for s in x["shows"]])


if __name__ == "__main__":
    main()
