"""올림픽공원 2025 입출차·공연·날씨 연계 데이터를 전부 받아 data/raw/linked_2025.json 에 둔다.

키는 저장소 루트 .env 의 KCISA_KEY 에서 읽는다. 키를 화면에 찍지 않는다.
"""
import json
import pathlib
import sys
import time
import urllib.error
import xml.etree.ElementTree as ET
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = "https://api.kcisa.kr/openapi/API_CPM_009/request"
ROWS = 1000


def read_key() -> str:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("KCISA_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def parse(xml: str) -> dict:
    root = ET.fromstring(xml)
    items = [{c.tag: (c.text or "") for c in it} for it in root.iter("item")]
    return {
        "response": {
            "header": {"resultCode": root.findtext("header/resultCode")},
            "body": {"totalCount": root.findtext("body/totalCount"), "items": {"item": items}},
        }
    }


def fetch(key: str, page: int) -> dict:
    q = urllib.parse.urlencode({"serviceKey": key, "numOfRows": ROWS, "pageNo": page})
    # JSON 응답은 DESCRIPTION(주차대수·날씨)이 비어서 온다. XML 로 받는다.
    req = urllib.request.Request(f"{URL}?{q}")
    for wait in (10, 20, 40, 60, 90):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return parse(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            print(f"  429 · {wait}초 쉬고 다시")
            time.sleep(wait)
    raise SystemExit("429 가 풀리지 않는다")


def main() -> int:
    key = read_key()
    if not key:
        print("KCISA_KEY 가 .env 에 없다")
        return 1
    items, page, total = [], 1, None
    while True:
        body = fetch(key, page)
        resp = body.get("response", body)
        header = resp.get("header", {})
        if header.get("resultCode") not in ("0000", "00", None):
            print("오류:", header.get("resultCode"), header.get("resultMsg"))
            return 2
        b = resp.get("body", {})
        total = int(b.get("totalCount", 0) or 0)
        got = (b.get("items") or {}).get("item") or []
        if isinstance(got, dict):
            got = [got]
        items.extend(got)
        print(f"{page}쪽 {len(got)}건 · 누적 {len(items)}/{total}")
        if not got or len(items) >= total:
            break
        page += 1
        time.sleep(6)  # 5초에 한 번만 받는다
    out = ROOT / "data" / "raw" / "linked_2025.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print("저장:", out, len(items), "건")
    return 0


if __name__ == "__main__":
    sys.exit(main())
