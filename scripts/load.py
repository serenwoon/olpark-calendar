"""linked_2025.json 을 시간대별 행으로 푼다."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEYS = "주차대수|방문객|기온|풍향|강수량|습도|휴일|공연명|공연관람객수"
PAT = re.compile(rf"({KEYS}):\s*(.*?)\s*(?=,\s*(?:{KEYS}):|$)", re.S)


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def rows():
    out = []
    for x in json.loads((ROOT / "data/raw/linked_2025.json").read_text(encoding="utf-8")):
        m = dict(PAT.findall((x["DESCRIPTION"] or "") + "," + (x["TITLE"] or "")))
        ts = x["ISSUED_DATE"]
        out.append({
            "id": int(x["LOCAL_ID"]), "date": ts[:10], "hour": int(ts[11:13]),
            "cars": num(m.get("주차대수")), "visitors": num(m.get("방문객")),
            "temp": num(m.get("기온")), "rain": num(m.get("강수량")) or 0.0,
            "holiday": (m.get("휴일") or "").strip(),
            "show": (m.get("공연명") or "").strip(), "aud": num(m.get("공연관람객수")) or 0.0,
        })
    out.sort(key=lambda r: r["id"])
    return out
