import json, re, sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))
from teachers import teachers

data = json.load(open(REPO_ROOT / "data" / "results.json", encoding="utf-8"))

KZ_MAP = str.maketrans({'Қ':'К','қ':'к','Ғ':'Г','ғ':'г','Ү':'У','ү':'у','Ұ':'У','ұ':'у',
    'Ә':'А','ә':'а','Ө':'О','ө':'о','Ң':'Н','ң':'н','Һ':'Х','һ':'х','І':'И','і':'и'})
def normalize(s): return s.translate(KZ_MAP)

DAY_ORDER = ["Понедельник","Вторник","Среда","Четверг","Пятница","Суббота","Воскресенье"]
def clean_day(d):
    if not d:
        return ""
    parts = [p.strip() for p in d.split("/")]
    for p in parts:
        for ru in DAY_ORDER:
            if ru.lower() == p.lower():
                return ru
    return d

surnames_norm = sorted({normalize(t.split()[0]) for t in teachers}, key=len, reverse=True)

TYPE_DETECT = [
    (re.compile(r'лек', re.I), "Лекция"),
    (re.compile(r'практ|семин', re.I), "Практика"),
    (re.compile(r'лаб', re.I), "Лабораторная"),
]
TYPE_REMOVE_RE = re.compile(
    r'лекция|лек\.?\s*зан\.?|лекц\.?|практика|практ\.?\s*зан\.?|практ\.?|прак\.?|семинар|семин\.?|'
    r'лабораторная|лабор\.?\s*зан\.?|лаб\.?\s*зан\.?|лаборат\.?|лаб\.?',
    re.I
)
ONLINE_RE = re.compile(r'онлайн|online|coursera|zoom', re.I)
NAME_TAIL_RE = re.compile(r'^([\s.,]{0,2}[A-ZА-ЯЁ]\.?){1,2}')
GENERIC_NAME_RE = re.compile(r'[А-ЯЁӘҒҚҢӨҰҮҺІ][а-яёәғқңөұүһі]{2,20}\s?[А-ЯЁӘҒҚҢӨҰҮҺІ]\.\s?[А-ЯЁӘҒҚҢӨҰҮҺІ]?\.?')
TRAILING_PAREN_NAME_RE = re.compile(r'\(\s*[А-ЯЁӘҒҚҢӨҰҮҺІ][а-яёәғқңөұүһі]{2,15}\s*\)\s*$')

TIME_RE = re.compile(r'^\s*(\d{1,2})\s*[.:]\s*(\d{2})\s*[-\u2013\u2014]\s*(\d{1,2})\s*[.:]\s*(\d{2})\s*$')

def parse_time(t):
    """Accepts '8.30-9.20' and '18:10-19:00' (dot or colon, hyphen or dash)."""
    m = TIME_RE.match(t or "")
    if not m:
        return None, None, None, None
    h1, m1, h2, m2 = map(int, m.groups())
    return f"{h1:02d}:{m1:02d}", f"{h2:02d}:{m2:02d}", h1*60+m1, h2*60+m2

def detect_type(text):
    for pat, label in TYPE_DETECT:
        if pat.search(text):
            return label
    return "Занятие"

def strip_all_names(text):
    s = text
    ntext = normalize(s)
    spans = []
    for sn in surnames_norm:
        for m in re.finditer(re.escape(sn), ntext, re.I):
            spans.append((m.start(), m.end()))
    spans.sort(key=lambda x: (x[0], -(x[1]-x[0])))
    chosen = []
    last_end = -1
    for st, en in spans:
        if st >= last_end:
            chosen.append((st, en))
            last_end = en
    for st, en in sorted(chosen, key=lambda x: -x[0]):
        j = en
        while j < len(s) and s[j].isalpha() and s[j].islower():
            j += 1
        m2 = NAME_TAIL_RE.match(s[j:j+10])
        if m2:
            j += m2.end()
        s = s[:st] + " " + s[j:]
    s = GENERIC_NAME_RE.sub(' ', s)
    s = TRAILING_PAREN_NAME_RE.sub(' ', s)
    return s

def detect_room(text):
    m = re.search(r'ауд\.?\s*№?\s*[:\-]?\s*([A-Za-zА-Яа-яЁё0-9\-]{2,10})', text, re.I)
    if m:
        return m.group(1).strip(" .")
    if ONLINE_RE.search(text):
        return "Онлайн"
    m = re.search(r'([0-9]{2,4}\s*-\s*[0-9A-Za-zА-Яа-яЁё]{1,4})\s*$', text)
    if m:
        return m.group(1).replace(" ", "")
    m = re.search(r'([0-9]{3,4})\s*$', text)
    if m:
        return m.group(1)
    # Last resort: a room-code-shaped token anywhere in the string (handles
    # trailing extra notes like "+ис-26типо" or "+3 года" after the room).
    all_matches = re.findall(r'[0-9]{2,4}\s*-\s*[0-9A-Za-zА-Яа-яЁё]{1,4}', text)
    if all_matches:
        return all_matches[-1].replace(" ", "")
    return "?"

def clean_discipline(text, room):
    s = text
    if room and room != "?":
        s = s.replace(room, " ")
    s = TYPE_REMOVE_RE.sub(' ', s)
    s = re.sub(r'ауд\.?', ' ', s, flags=re.I)
    s = ONLINE_RE.sub(' ', s)
    s = re.sub(r'[\/\|]+', ' ', s)
    s = re.sub(r'\(\s*\)', ' ', s)
    s = re.sub(r'[.,;:\-]+\s*$', '', s.strip())
    s = re.sub(r'^\s*[.,;:\-]+', '', s)
    s = re.sub(r'\s{2,}', ' ', s).strip(" ,./-")
    return s.strip()

def norm_room(r):
    r = r.strip()
    if r.upper() in ("ОНЛАЙН","ONLINE"):
        return "Онлайн"
    def upper_tail(m):
        return m.group(1) + (m.group(2) or '') + m.group(3).upper()
    r = re.sub(r'([0-9])(-?)([а-яё])$', upper_tail, r)
    r = re.sub(r'^([а-яё])', lambda m: m.group(1).upper(), r)
    return r

leftover_room_re = re.compile(r'\b[0-9]{2,4}\s*-\s*[0-9A-Za-zА-Яа-яЁё]{1,3}\b')

parsed = []
for d in data:
    day = clean_day(d["День"])
    t0, t1, m0, m1 = parse_time(d["Время"])
    if t0 is None:
        print(f"WARNING: dropped row, unparseable time {d['Время']!r}: {d['Преподаватель']} / {d['День']} / {d['Занятие'][:50]!r}", file=sys.stderr)
        continue
    text = d["Занятие"]
    stripped = strip_all_names(text)
    stripped = re.sub(r'(\d)-/([A-Za-zА-Яа-яЁё])', r'\1-\2', stripped)  # fix stray "-/" typos e.g. "403-/С"
    room = detect_room(stripped)
    if room == "?":
        room = detect_room(text)
    if room == "?":
        if "класс" in stripped.lower():
            room = "B-class"
            stripped = re.sub(r'в?\s*класс', ' ', stripped, flags=re.I)
        elif "дуальн" in stripped.lower():
            room = "Дуальное обучение"
            stripped = re.sub(r'дуальн\w*(\s+обучени\w*)?', ' ', stripped, flags=re.I)
    room = norm_room(room)
    ttype = detect_type(text)
    is_online = bool(ONLINE_RE.search(text))
    discipline = clean_discipline(stripped, room)
    discipline = leftover_room_re.sub(lambda m: '' if m.group(0).replace(' ','') != room.replace(' ','') else m.group(0), discipline)
    discipline = re.sub(r'\s{2,}', ' ', discipline).strip(" ,./-")
    discipline = discipline.rstrip(" л")
    if not discipline:
        discipline = "Занятие"
    discipline = discipline[0].upper() + discipline[1:]

    parsed.append({
        "teacher": d["Преподаватель"],
        "level": d["Уровень/Курс"],
        "group": d["Группа/Поток"],
        "day": day,
        "start": t0, "end": t1, "startMin": m0, "endMin": m1,
        "room": room,
        "type": ttype,
        "online": is_online,
        "discipline": discipline,
    })

# ---- New bell grid (from Nov 2026): 50-min slots. A lab occupies two consecutive slots. ----
SLOTS = ["08:30","09:35","10:40","12:00","13:05","14:10","15:10","16:10","17:10","18:10","19:10","20:10","21:10"]
SLOT_MIN = [int(x[:2])*60+int(x[3:]) for x in SLOTS]
SLOT_LEN = 50
def fmt(m): return f"{m//60:02d}:{m%60:02d}"

def snap_start(m):
    """Snap a legacy start (15:15, 16:20, 17:25, 18:30, 20:30...) to the nearest grid slot."""
    return min(SLOT_MIN, key=lambda s: abs(s-m))

def set_time(item, start_min, end_min):
    item["startMin"], item["endMin"] = start_min, end_min
    item["start"], item["end"] = fmt(start_min), fmt(end_min)

for item in parsed:
    s0 = snap_start(item["startMin"])
    set_time(item, s0, s0 + SLOT_LEN)

# Manual schedule changes that are not yet in the Excel files: data/overrides.json
ov_path = REPO_ROOT / "data" / "overrides.json"
overrides = json.load(open(ov_path, encoding="utf-8")) if ov_path.exists() else []
for o in overrides:
    hit = [p for p in parsed if normalize(o["teacher"]).lower() in normalize(p["teacher"]).lower()
           and p["day"] == o["day"] and p["type"] == o["type"]
           and normalize(o["discipline"]).lower() in normalize(p["discipline"]).lower()
           and (not o.get("group") or normalize(o["group"]).lower() in normalize(p["group"]).lower())]
    if not hit:
        print(f"WARNING: override matched nothing: {o}", file=sys.stderr)
    for p in hit:
        s0 = snap_start(int(o["start"][:2])*60+int(o["start"][3:]))
        set_time(p, s0, s0 + SLOT_LEN)
        if o.get("room"): p["room"] = o["room"]

# Labs = two consecutive slots (end = start of next slot + 50 min)
for item in parsed:
    if item["type"] == "Лабораторная":
        i = SLOT_MIN.index(item["startMin"])
        if i + 1 < len(SLOT_MIN):
            set_time(item, item["startMin"], SLOT_MIN[i+1] + SLOT_LEN)

cfg_path = REPO_ROOT / "data" / "config.json"
publish = json.load(open(cfg_path, encoding="utf-8")).get("publish_teachers", []) if cfg_path.exists() else []
if publish:
    before = len(parsed)
    parsed = [p for p in parsed if p["teacher"] in publish]
    print(f"publish filter: kept {len(parsed)} of {before} lessons for {publish}")

json.dump(parsed, open(REPO_ROOT / "data" / "parsed_lessons.json","w",encoding="utf-8"), ensure_ascii=False)
print("parsed", len(parsed))
