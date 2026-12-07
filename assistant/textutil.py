"""Text helpers: normalising a question, tokenising, light stemming, and a small synonym list.

No external libraries are used, so everything here is easy to explain: lower-case, drop filler words, cut simple
suffixes (leaves/leave -> leav), and expand a few everyday words an employee might use instead of the handbook's words
(RAM -> memory, resign -> notice, wedding -> marriage).
"""
from __future__ import annotations

import re

STOP = set("""a an the is are was were be been being do does did done i me my mine we our you your yours it its of to in on at
for from by with and or but if as that this these those what which who whom how when where why can could should would will
shall may might must have has had get gets got give gives there any some about tell please also so than then not am into
out up per us they them their he she his her one tell know want need like ok hi hello thanks thank just still really very
said says told true correct right wrong sure actually must come comes coming mention mentioned
policy policies rule rules handbook company tarangini employee employees staff people everyone someone anyone allowed
entitled eligible take takes taking side maximum minimum max min most least highest lowest happen happens happened
together kind""".split())

# phrases rewritten before tokenising (employees do not use the handbook's words)
PHRASES = [
    (r"\bwfh\b", "work from home"),
    (r"\bcomp[- ]?offs?\b", "compensatory off"),
    (r"\bf ?& ?f\b|\bfnf\b", "full and final settlement"),
    (r"\bpassed away\b|\bpasses away\b|\bpass away\b", "death died bereavement"),
    (r"\bdoctor'?s? (note|letter|certificate)\b|\bmedical (note|certificate|proof)\b", "medical certificate doctor"),
    (r"\bpaid time off\b|\bpto\b|\bannual leave\b|\bprivilege leave\b|\bvacation\b|\bholiday leave\b", "earned leave"),
    (r"\bwi[- ]?fi\b", "wifi"),
    (r"\bhand ?in my notice\b", "notice period resign"),
    (r"\bcheck[- ]?up\b", "health check-up"),
    (r"\bper diem\b|\bfood allowance\b|\bmeal allowance\b|\bda\b", "daily allowance"),
    (r"\bmediclaim\b|\bhealth cover\b|\bmedical insurance\b", "health insurance"),
    (r"\bwork(?:ing)? remotely\b|\bfully remote\b", "fully remotely work from home"),
    (r"\bpay ?day\b|\bsalary date\b|\bwhen (?:is|do) (?:i|we) (?:get )?paid\b", "salary payment last working day"),
    (r"\bhow (many|much|long|often|old|far|soon|early|late)\b", " "),
    (r"\bwhat (is|are|was|were|'s) (the|a|an)\b", " "),
]

SYN = {
    "cover": ["insured", "sum"], "coverage": ["insured", "sum"], "ram": ["memory"], "memory": ["ram"], "resign": ["resignation"], "resignation": ["notice", "resign"],
    "quit": ["notice", "resign"], "fired": ["notice", "ends", "employment"], "terminated": ["notice", "ends"],
    "remote": ["home", "remotely"], "hybrid": ["home"], "lodging": ["hotel"], "accommodation": ["hotel"],
    "stay": ["hotel"], "wedding": ["marriage"], "married": ["marriage"], "marry": ["marriage"],
    "dies": ["bereavement", "death"], "died": ["bereavement", "death"], "death": ["bereavement"],
    "funeral": ["bereavement"], "baby": ["maternity", "paternity", "birth", "child"],
    "newborn": ["maternity", "paternity", "birth"], "pregnant": ["maternity"], "pregnancy": ["maternity"],
    "father": ["paternity"], "dad": ["paternity"], "mother": ["maternity"], "adopt": ["adoption", "paternity"],
    "ill": ["sick"], "illness": ["sick"], "unwell": ["sick"], "fever": ["sick"], "injury": ["sick"],
    "wifi": ["internet"], "broadband": ["internet"], "phone": ["mobile"], "cell": ["mobile"],
    "boss": ["manager"], "supervisor": ["manager"], "bike": ["two-wheeler"], "scooter": ["two-wheeler"],
    "car": ["vehicle"], "petrol": ["vehicle", "km"], "mileage": ["km", "vehicle"], "kilometre": ["km"],
    "encash": ["paid", "payout"], "encashed": ["paid", "payout"], "payout": ["paid"], "cash": ["paid", "payout"],
    "fly": ["flight"], "flights": ["flight"], "plane": ["flight"], "train": ["trains"],
    "ram.": ["memory"], "laptops": ["laptop"], "computer": ["laptop"], "notebook": ["laptop"],
    "bonus": ["bonus"], "referral": ["refer"], "refer": ["referral"], "late": ["arrival"],
    "overtime": ["compensatory", "weekend"], "saturday": ["weekend", "weekly"], "sunday": ["weekend", "weekly"],
    "credited": ["paid"], "credit": ["paid"], "deposited": ["paid"], "transferred": ["paid"], "lose": ["lost"],
    "loses": ["lost"], "losing": ["lost"], "abroad": ["international", "outside"], "overseas": ["international", "outside"],
    "foreign": ["international", "outside"], "country": ["outside", "india"], "countries": ["outside", "india"],
    "payslip": ["payslips"], "tax": ["income"], "form16": ["form"],
    "dress": ["dress"], "clothes": ["dress"], "jeans": ["dress"], "attire": ["dress"],
    "complaint": ["grievance", "harassment"], "complain": ["grievance"], "harass": ["harassment"],
    "course": ["learning", "certification"], "training": ["learning", "training"], "exam": ["certification"],
    "internship": ["interns"], "intern": ["interns"], "fresher": ["new", "joiner"], "joiner": ["joiners"],
    "insurance": ["insurance"], "parents": ["parents"], "in-laws": ["parents-in-law"],
    "gift": ["gifts"], "gifts": ["gift"], "freelance": ["outside"], "freelancing": ["outside", "paid"],
    "hours": ["hour"], "timing": ["hours"], "timings": ["hours"], "shift": ["night"], "cab": ["cab"],
    "probation": ["probation"], "confirmation": ["confirmed", "probation"], "confirmed": ["confirmation"],
    "wage": ["salary"], "ctc": ["ctc"], "pf": ["provident"], "epf": ["provident"],
    "id": ["card"], "badge": ["card"], "visitor": ["visitors"], "guest": ["visitors"],
}


def normalise(text: str) -> str:
    t = text.lower().replace("\u2019", "'")
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    for pat, rep in PHRASES:
        t = re.sub(pat, f" {rep} ", t)
    return t


def stem(w: str) -> str:
    if len(w) <= 3 or any(c.isdigit() for c in w):
        return w
    if w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("ing") and len(w) > 5:
        w = w[:-3]
    elif w.endswith("ed") and len(w) > 4:
        w = w[:-2]
    elif w.endswith("es") and len(w) > 4 and (w[-3] in "sxz" or w.endswith(("ches", "shes"))):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us")) and len(w) > 3:
        w = w[:-1]
    if w.endswith("e") and len(w) > 3:
        w = w[:-1]
    return w


WORD = re.compile(r"[a-z]+\d*|\d+(?:\.\d+)?")


def words(text: str) -> list[str]:
    return WORD.findall(normalise(text))


def stems(text: str, drop_stop: bool = True) -> list[str]:
    return [stem(w) for w in words(text) if not (drop_stop and w in STOP)]


def groups(question: str) -> list[frozenset[str]]:
    """One group per content word of the question: the word's stem plus the stems of its synonyms.

    A group counts as 'covered' when ANY member appears, so 'RAM' is covered by a section that says 'memory'."""
    seen: set[frozenset[str]] = set()
    out: list[frozenset[str]] = []
    for w in words(question):
        if w in STOP:
            continue
        g = frozenset({stem(w)} | {stem(s) for s in SYN.get(w, [])})
        if g not in seen:
            seen.add(g)
            out.append(g)
    return out
