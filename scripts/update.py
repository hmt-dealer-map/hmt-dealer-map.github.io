#!/usr/bin/env python3
"""야마하 공식 딜러/서비스점 목록을 읽어 data/dealers.json 을 갱신한다.

- 원본: https://www.ysk.co.kr/support/find_dealer.php
- 표준 라이브러리만 사용 (GitHub 자동 작업에서 그대로 실행)
- 읽어 온 점포 수가 0이거나 직전보다 30% 넘게 줄면 저장하지 않고 실패로 끝낸다
  (사이트 구조 변경·접속 오류로 지도가 비는 것을 막기 위함)

사용: python3 scripts/update.py [--html 저장해 둔.html]
"""
import datetime
import json
import pathlib
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser

SRC = "https://www.ysk.co.kr/support/find_dealer.php"
ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "dealers.json"
SGG = ROOT / "data" / "sgg.geojson"
MANUAL = ROOT / "data" / "manual.json"
KST = datetime.timezone(datetime.timedelta(hours=9))

TYPE = {"1": "4S", "2": "딜러", "3": "서비스"}
REG = {
    "서울특별시": "서울", "서울": "서울", "경기도": "경기", "경기": "경기", "인천광역시": "인천", "인천": "인천",
    "강원도": "강원", "강원특별자치도": "강원", "강원": "강원", "충청북도": "충북", "충북": "충북",
    "충청남도": "충남", "충남": "충남", "대전광역시": "대전", "대전": "대전", "세종시": "세종",
    "세종특별자치시": "세종", "세종": "세종", "전라북도": "전북", "전북특별자치도": "전북", "전북": "전북",
    "전라남도": "전남", "전남": "전남", "광주광역시": "광주", "광주": "광주", "경상북도": "경북", "경북": "경북",
    "대구광역시": "대구", "대구": "대구", "경상남도": "경남", "경남": "경남", "부산광역시": "부산", "부산": "부산",
    "울산광역시": "울산", "울산": "울산", "제주도": "제주", "제주특별자치도": "제주", "제주": "제주",
}
LABEL = {"t": "구분", "n": "점포명", "rep": "대표", "a": "주소", "tel": "전화", "fax": "팩스", "mob": "휴대폰", "pos": "위치"}


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


class Rows(HTMLParser):
    """<tr data-store-item> 행마다 칸 텍스트, 구분 이미지, 약도 링크 속성을 모은다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr" and "data-store-item" in a:
            self.row = {"cells": [], "img": "", "map": {}}
        elif self.row is None:
            return
        elif tag == "td":
            self.cell = []
        elif tag == "img" and not self.row["img"]:
            self.row["img"] = a.get("src", "")
        elif tag == "a" and "btn-map" in (a.get("class") or ""):
            self.row["map"] = a

    def handle_endtag(self, tag):
        if self.row is None:
            return
        if tag == "td" and self.cell is not None:
            self.row["cells"].append(clean("".join(self.cell)))
            self.cell = None
        elif tag == "tr":
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def fetch():
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(SRC, headers={"User-Agent": "Mozilla/5.0 (hmt-dealer-map updater)"})
            raw = urllib.request.urlopen(req, timeout=40).read()
            for enc in ("utf-8", "cp949"):
                try:
                    return raw.decode(enc)
                except UnicodeDecodeError:
                    pass
            return raw.decode("utf-8", "replace")
        except Exception as e:  # 일시 오류는 재시도
            last = e
            time.sleep(10 * (i + 1))
    raise SystemExit(f"원본 사이트 접속 실패: {last}")


def num(v):
    try:
        f = float(v)
        return round(f, 6) if f else None
    except (TypeError, ValueError):
        return None


def parse(html):
    p = Rows()
    p.feed(html)
    out = []
    for r in p.rows:
        c, m = r["cells"] + [""] * 9, r["map"]
        t = TYPE.get((re.search(r"type(\d)", r["img"]) or [None, m.get("data-etc4", "")])[1])
        sid = m.get("data-idx", "")
        if not t or not sid.isdigit() or not c[2]:
            continue
        reg = REG.get(c[1], c[1][:2])
        out.append({
            "id": int(sid), "t": t, "r": reg, "n": c[2], "rep": c[3], "a": c[4] or clean(m.get("data-address")),
            "tel": c[5], "fax": c[6], "mob": c[7], "lat": num(m.get("data-lat")), "lng": num(m.get("data-lng")),
        })
    return out


def nkey(s):
    """점포명 비교용: 공백·기호 제거"""
    return re.sub(r"[\s()·.,\-_]", "", s or "")


def rkey(a):
    """주소 비교용: '달구벌대로627길 13-13' → '달구벌대로627길13-13'"""
    m = re.search(r"(\S+(?:로|길))\s*(\d+(?:-\d+)?)", a or "")
    return (m.group(1) + m.group(2)) if m else ""


def same_store(a, b):
    if a.get("r") and b.get("r") and a["r"] != b["r"]:
        return False
    return (nkey(a["n"]) and nkey(a["n"]) == nkey(b["n"])) or (rkey(a["a"]) and rkey(a["a"]) == rkey(b["a"]))


def load_manual(home):
    """data/manual.json 의 점포 중 홈페이지에 아직 없는 것만 돌려준다."""
    if not MANUAL.exists():
        return [], []
    out, done = [], []
    for m in json.loads(MANUAL.read_text(encoding="utf-8")).get("stores", []):
        s = {k: m.get(k, "") for k in ("id", "t", "n", "rep", "a", "tel", "fax", "mob")}
        s["id"] = int(s["id"])
        s["r"] = m.get("r") or REG.get((s["a"].split() or [""])[0], (s["a"] or "")[:2])
        s["lat"], s["lng"] = num(m.get("lat")), num(m.get("lng"))
        s["m"] = 1
        if any(same_store(s, h) for h in home):
            done.append(s["n"])
        else:
            out.append(s)
    return out, done


def load_sgg():
    feats = json.loads(SGG.read_text(encoding="utf-8"))["features"]
    out = []
    for f in feats:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        xs = [x for poly in polys for ring in poly for x, _ in ring]
        ys = [y for poly in polys for ring in poly for _, y in ring]
        out.append((min(xs), min(ys), max(xs), max(ys), polys, f["properties"]))
    return out


def inside(x, y, ring):
    hit = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def district(x, y, sggs):
    for x0, y0, x1, y1, polys, p in sggs:
        if x0 <= x <= x1 and y0 <= y <= y1:
            for poly in polys:
                if inside(x, y, poly[0]) and not any(inside(x, y, h) for h in poly[1:]):
                    nm = p["nm"]
                    m = re.match(r"^(.+?시)(.+구)$", nm)
                    return p["sgg"], (m.group(1) + " " + m.group(2) if m else nm)
    return "", ""


def main():
    args = sys.argv[1:]
    html = pathlib.Path(args[1]).read_text(encoding="utf-8") if args[:1] == ["--html"] else fetch()
    new = parse(html)
    old = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {"stores": [], "log": []}
    prev = old.get("stores", [])
    if not new:
        raise SystemExit("점포를 하나도 읽지 못했습니다 — 원본 사이트 구조가 바뀌었는지 확인이 필요합니다. 기존 데이터는 그대로 둡니다.")
    if prev and len(new) < len([s for s in prev if not s.get("m")]) * 0.7:
        raise SystemExit(f"점포 수가 {len(prev)} → {len(new)}로 크게 줄었습니다. 오류일 수 있어 저장하지 않습니다. 원본 사이트를 직접 확인하세요.")

    manual, done = load_manual(new)
    new += manual
    if done:
        print("직접 추가했던 점포가 홈페이지에 올라와 홈페이지 정보로 대체:", ", ".join(done), "→ data/manual.json 에서 지워도 됩니다")
    by_id = {s["id"]: s for s in prev}
    prev_manual = [s for s in prev if s.get("m")]

    def old_of(s):
        o = by_id.get(s["id"]) or by_key.get((s["n"], s["a"]))
        if not o and not s.get("m"):  # 직접 추가했던 점포가 홈페이지에 올라온 경우 같은 점포로 본다
            o = next((p for p in prev_manual if same_store(p, s)), None)
        return o

    by_key = {(s["n"], s["a"]): s for s in prev}
    sggs = None
    for s in new:
        o = old_of(s)
        if s["lat"] is None and o:  # 좌표가 빠지면 직전 값 유지
            s["lat"], s["lng"] = o.get("lat"), o.get("lng")
        if o and o.get("lat") == s["lat"] and o.get("lng") == s["lng"] and o.get("sgg"):
            s["sgg"], s["sggnm"] = o["sgg"], o.get("sggnm", "")
        elif s["lat"] is not None:
            sggs = sggs or load_sgg()
            s["sgg"], s["sggnm"] = district(s["lng"], s["lat"], sggs)
        else:
            s["sgg"], s["sggnm"] = "", ""

    seen, added, changed = set(), [], []
    for s in new:
        o = old_of(s)
        if not o:
            added.append(f"{s['n']} ({s['r']}, {'서비스점' if s['t'] == '서비스' else s['t'] if s['t'] == '4S' else '딜러점'})" + (" — 직접 추가(홈페이지 반영 전)" if s.get("m") else ""))
            continue
        seen.add(o["id"])
        what = [LABEL[k] for k in ("t", "n", "rep", "a", "tel", "fax", "mob") if (o.get(k) or "") != (s.get(k) or "")]
        if o.get("lat") is not None and s["lat"] is not None and (abs(o["lat"] - s["lat"]) > 0.0003 or abs(o["lng"] - s["lng"]) > 0.0003):
            what.append(LABEL["pos"])
        if o.get("m") and not s.get("m"):
            what.insert(0, "홈페이지 반영")
        if what:
            label = s["n"] if o["n"] == s["n"] else f"{o['n']} → {s['n']}"
            changed.append({"n": label, "what": "·".join(what) + " 변경"})
    removed = [f"{o['n']} ({o['r']})" for o in prev if o["id"] not in seen]

    now = datetime.datetime.now(KST)
    data = dict(old)
    data["source"] = SRC
    data["checked"] = now.strftime("%Y-%m-%d %H:%M")
    data["stores"] = new
    log = list(old.get("log", []))
    if added or removed or changed:
        data["asOf"] = now.strftime("%Y-%m-%d")
        parts = [f"신규 {len(added)}" if added else "", f"폐점·삭제 {len(removed)}" if removed else "", f"정보 변경 {len(changed)}" if changed else ""]
        log.append({"date": data["asOf"], "kind": "자동 갱신", "note": " · ".join(p for p in parts if p) + f" (현재 {len(new)}곳)",
                    "added": added, "removed": removed, "changed": changed})
    data["log"] = log[-200:]
    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"확인 완료: {len(new)}곳 · 신규 {len(added)} · 폐점 {len(removed)} · 변경 {len(changed)}")


if __name__ == "__main__":
    main()
