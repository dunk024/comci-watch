# 컴시간 시간표(JSON) -> 캘린더 구독 파일(.ics) 만들기
# 체육플래너 저장소가 평일 07:00, 16:00에 만드는 시간표 JSON을 읽어
# 선생님마다 ics/<학교코드>/<이름의 UTF-8 16진수>.ics 로 저장한다.
import json, os, urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://dunk024.github.io/pe-planner/comci/"
TIMES = {"1": "09:00", "2": "09:55", "3": "10:50", "4": "11:45",
         "5": "13:30", "6": "14:25", "7": "15:20", "8": "16:05"}
LESSON_MIN = 45
KST = timezone(timedelta(hours=9))


def get(url):
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    # 한 줄은 75바이트까지 (한글은 3바이트라 글자 중간에서 자르지 않게)
    out, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur)
            cur = b""
        cur += b
    out.append(cur)
    return "\r\n ".join(x.decode("utf-8") for x in out)


def split_lesson(t):
    # "102 체육" -> ("1-2", "1학년 2반", "체육")
    parts = t.split(" ", 1)
    if len(parts) == 2 and parts[0].isdigit() and len(parts[0]) == 3:
        g, c = parts[0][0], int(parts[0][1:])
        return f"{g}-{c}", f"{g}학년 {c}반", parts[1]
    return "", "", t


def make(code, school_name, name, days, stamp):
    hexname = name.encode("utf-8").hex()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//comci-watch//KO",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{esc('컴시간 ' + name)}",
             "X-WR-TIMEZONE:Asia/Seoul",
             "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for date in sorted(days):
        for period in sorted(days[date], key=lambda p: int(p)):
            if period not in TIMES:
                continue
            les = days[date][period]
            short, long_, subj = split_lesson(les.get("t", ""))
            changed = bool(les.get("c"))
            y, m, d = map(int, date.split("-"))
            hh, mm = map(int, TIMES[period].split(":"))
            start = datetime(y, m, d, hh, mm, tzinfo=KST)
            end = start + timedelta(minutes=LESSON_MIN)
            title = ("[변경] " if changed else "") + (f"{short} {subj}" if short else subj) + f" ({period}교시)"
            desc = f"{period}교시 {start:%H:%M}~{end:%H:%M}"
            if long_:
                desc += f"\n{long_} {subj}"
            if changed:
                desc += "\n바뀐 수업"
            u = lambda x: x.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            lines += ["BEGIN:VEVENT",
                      f"UID:{code}-{hexname}-{date}-{period}@comci-watch",
                      f"DTSTAMP:{stamp}",
                      f"DTSTART:{u(start)}", f"DTEND:{u(end)}",
                      f"SUMMARY:{esc(title)}",
                      f"DESCRIPTION:{esc(desc)}"]
            if long_:
                lines.append(f"LOCATION:{esc(long_)}")
            lines += ["TRANSP:OPAQUE", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    path = os.path.join("ics", code, hexname + ".ics")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = "\r\n".join(fold(l) for l in lines) + "\r\n"
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body)


def main():
    schools = get(BASE + "schools.json")
    for s in schools:
        code = str(s["code"])
        data = get(BASE + code + ".json")
        # DTSTAMP는 시간표가 받아진 시각으로 (내용이 같으면 파일도 같게 해서 쓸데없는 커밋을 막음)
        at = datetime.fromisoformat(data["at"].replace("Z", "+00:00"))
        stamp = at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        for name, t in data.get("teachers", {}).items():
            make(code, data.get("schoolName", ""), name, t.get("days", {}), stamp)
        print(code, len(data.get("teachers", {})), "명")


if __name__ == "__main__":
    main()
