"""올림픽수영장 강좌정보(공공데이터포털 파일데이터 15101610)에서 이번 달 강좌의 요일·시간·정원을 뽑는다.

받기에 실패하면 저장해 둔 data/courses.json 을 그대로 쓴다.
"""
import csv
import datetime as dt
import io
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "courses.json"
PK, DETAIL = "15101610", "uddi:5b905746-38c5-406a-8d8e-b0f218f7b421"
PAGE = f"https://www.data.go.kr/data/{PK}/fileData.do"
DOW = "월화수목금토일"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 olpark-calendar", "Referer": PAGE})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def download() -> str:
    meta = json.loads(_get(
        "https://www.data.go.kr/tcs/dss/selectFileDataDownload.do"
        f"?publicDataPk={PK}&publicDataDetailPk={DETAIL}&fileDetailSn=1&recommendDataYn=Y"))
    b = _get(f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={meta['atchFileId']}&fileDetailSn=1&insertDataPrcus=N")
    for enc in ("utf-8-sig", "cp949"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    raise ValueError("강좌 파일의 글자 인코딩을 알 수 없다")


def parse(text: str, today: dt.date) -> dict:
    rows = list(csv.DictReader(io.StringIO(text)))
    ref = (today + dt.timedelta(days=3)).isoformat()      # 월말에는 다음 달 강좌를 보여 준다
    month = ref[:7]
    out = []
    for r in rows:
        if "~" not in r["시작종료시간"] or "~" not in r["시작종료일자"]:
            continue
        begin, end = r["시작종료일자"].split("~")
        if not (begin <= ref <= end):
            continue
        # 끝나는 날이 9999-12-31 로 남아 있는 지난 방학특강은 방학 달이 아니면 뺀다
        if r["강좌코드명"].strip() == "방학특강" and month[5:] not in ("01", "02", "07", "08"):
            continue
        a, b = r["시작종료시간"].split("~")
        parts = [d.strip() for d in r["요일"].split(",")]
        days = [DOW.index(d) for d in parts if d in DOW]                       # 괄호 친 요일(선택)은 뺀다
        opt = [DOW.index(d.strip("()")) for d in parts if d.startswith("(") and d.strip("()") in DOW]
        try:
            cap = int(r["정원"])
        except ValueError:
            cap = 0
        out.append({"kind": r["강좌코드명"].strip(), "name": " ".join(r["강좌명"].split()), "days": days, "opt": opt,
                    "start": a.strip(), "end": b.strip(), "cap": cap, "who": r["강습반"].strip()})
    out.sort(key=lambda c: (c["kind"], c["start"], c["name"]))
    return {"month": month, "source": "한국체육산업개발주식회사_올림픽수영장 강좌정보", "courses": out}


def load(today: dt.date) -> dict:
    try:
        data = parse(download(), today)
        if data["courses"]:
            OUT.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return data
    except Exception as e:  # 받지 못하면 저장본으로
        print("강좌정보를 새로 받지 못했다:", type(e).__name__, e)
    return json.loads(OUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    d = load(dt.date.today())
    print(d["month"], len(d["courses"]), "개")
