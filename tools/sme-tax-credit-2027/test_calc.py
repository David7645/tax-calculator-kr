#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/sme-tax-credit-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 중소기업 취업자 소득세 감면 계산을 검증한다 (2026-12-26).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 같은 산식(조세특례제한법 제30조, 법률 제22152호 2026.12.22. 공포·2027.1.1. 시행:
청년 90%·1~4권역 5/6/7/10년, 청년 외 3년·70/75/80/90%, 과세기간별 한도 200만원, 종전 청년 5년 90%·청년 외 3년 70%,
청년 만 15~34세(병역 최대 6년 차감), 산출세액 추정 = 근로소득공제·기본공제 150만원×인원·국민연금 5.0% 공제 후 누진세율)으로
독립 계산해 대조한다.
"""
import json
import math
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/sme-tax-credit-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["when", "person", "age", "military", "region", "years", "salary", "deps", "calcBtn", "resetBtn",
       "resWarn", "resBadge", "resReason", "resRate", "resPeriod", "resYearStatus", "resCalcTax",
       "resGrossCredit", "resCredit", "resTotal", "resCapNote", "resNote", "cmpWarn", "cmpNote"] + \
      [f"cmpR{r}{k}" for r in range(1, 5) for k in ("Period", "Rate", "Status", "Credit")]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'', className:'',
  style:{ display:'' }, handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
Number.prototype.toLocaleString = function(){
  var n = Number(this);
  var neg = n < 0; if (neg) n = -n;
  var s = String(n);
  var parts = s.split('.');
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + parts.join('.');
};
var document = {
  getElementById: function(id){ return __els[id] || null; },
  addEventListener: function(){}
};
var window = {};
""".replace("__IDS__", json.dumps(IDS))

BOOT = r"""
__els.when.value = '2027';
__els.person.value = 'youth';
__els.age.value = '28';
__els.military.value = '0';
__els.region.value = '1';
__els.years.value = '1';
__els.salary.value = '40,000,000';
__els.deps.value = '1';
"""

HELPERS = r"""
function __set(id, val){
  var e = __els[id];
  e.value = String(val);
  var h = e.handlers['change'] || e.handlers['input'];
  if (h) h.call(e, {});
}
function __type(id, raw){
  var e = __els[id];
  e.value = String(raw);
  var h = e.handlers['input'] || e.handlers['change'];
  if (h) h.call(e, {});
}
function __calc(){ __els.calcBtn.handlers['click'].call(__els.calcBtn, {}); }
function __reset(){ __els.resetBtn.handlers['click'].call(__els.resetBtn, {}); }
function __state(){
  var cmp = [];
  for (var r = 1; r <= 4; r++) {
    cmp.push({ period: __els['cmpR' + r + 'Period'].textContent, rate: __els['cmpR' + r + 'Rate'].textContent,
               status: __els['cmpR' + r + 'Status'].textContent, credit: __els['cmpR' + r + 'Credit'].textContent });
  }
  return JSON.stringify({
    warn: __els.resWarn.textContent, cmpWarn: __els.cmpWarn.textContent,
    badge: __els.resBadge.textContent, badgeClass: __els.resBadge.className,
    reason: __els.resReason.textContent, rate: __els.resRate.textContent, period: __els.resPeriod.textContent,
    yearStatus: __els.resYearStatus.textContent, calcTax: __els.resCalcTax.textContent,
    gross: __els.resGrossCredit.textContent, credit: __els.resCredit.textContent,
    total: __els.resTotal.textContent, capNote: __els.resCapNote.textContent, note: __els.resNote.textContent,
    cmp: cmp, cmpNote: __els.cmpNote.textContent,
    when: __els.when.value, person: __els.person.value, age: __els.age.value, military: __els.military.value,
    region: __els.region.value, years: __els.years.value, salary: __els.salary.value, deps: __els.deps.value
  });
}
"""

CAP = 2_000_000
REGION_YOUTH = {1: (0.90, 5), 2: (0.90, 6), 3: (0.90, 7), 4: (0.90, 10)}
REGION_OTHER = {1: (0.70, 3), 2: (0.75, 3), 3: (0.80, 3), 4: (0.90, 3)}
OLD = {"youth": (0.90, 5), "other": (0.70, 3)}

WARN_SALARY = "연간 총급여를 0보다 큰 숫자로 입력해 주세요.(예: 40,000,000)"
WARN_YEARS = "최초 취업일부터의 경과 연차를 1 이상 숫자로 입력해 주세요.(예: 1)"
WARN_AGE = "만 나이를 숫자로 입력해 주세요.(예: 28)"


def js_round(x: float) -> int:
    return int(math.floor(x + 0.5))


def fmt(n) -> str:
    return f"{int(n):,}원"


def estimate_calc_tax(salary: int, deps: int) -> int:
    s = float(salary)
    if s <= 5_000_000:
        eid = s * 0.7
    elif s <= 15_000_000:
        eid = 3_500_000 + (s - 5_000_000) * 0.4
    elif s <= 45_000_000:
        eid = 7_500_000 + (s - 15_000_000) * 0.15
    elif s <= 100_000_000:
        eid = 12_000_000 + (s - 45_000_000) * 0.05
    else:
        eid = 14_750_000 + (s - 100_000_000) * 0.02
    eid = min(20_000_000.0, eid)

    month = js_round(s / 12.0)
    base = min(6_590_000, max(410_000, month))
    nps_month = int(math.floor((base * 0.05) / 10.0)) * 10
    nps = nps_month * 12

    basic = 1_500_000 * deps
    tax_base = int(math.floor(max(0.0, s - eid - basic - nps) / 1000.0)) * 1000

    tb = float(tax_base)
    if tb <= 14_000_000:
        calc = tb * 0.06
    elif tb <= 50_000_000:
        calc = tb * 0.15 - 1_260_000
    elif tb <= 88_000_000:
        calc = tb * 0.24 - 5_760_000
    elif tb <= 150_000_000:
        calc = tb * 0.35 - 15_440_000
    elif tb <= 300_000_000:
        calc = tb * 0.38 - 19_940_000
    elif tb <= 500_000_000:
        calc = tb * 0.40 - 25_940_000
    elif tb <= 1_000_000_000:
        calc = tb * 0.42 - 35_940_000
    else:
        calc = tb * 0.45 - 65_940_000
    return int(math.floor(calc + 1e-6))


def rule_of(when: str, person: str, region: int):
    if when == "2026":
        return OLD[person]
    return REGION_YOUTH[region] if person == "youth" else REGION_OTHER[region]


INVALID_KEYS = ["rate", "period", "yearStatus", "calcTax", "gross", "credit", "total", "capNote", "note"]


def expected(when, person, age, military, region, years, salary, deps):
    """None = 잘못된 입력."""
    if salary is None or salary <= 0:
        return None
    if years is None or years < 1:
        return None
    if person == "youth" and (age is None or age < 1):
        return None
    mil = 0 if (military is None or military < 0) else min(6, military)

    youth_eligible = True
    reason = ""
    if person == "youth":
        eff = age - mil
        youth_eligible = 15 <= eff <= 34
        if youth_eligible:
            reason = f"병역 {mil}년 차감 후 만 {eff}세 — 청년 요건 충족" if mil > 0 else ""
        else:
            reason = f"병역 {mil}년 차감 후 만 {eff}세 — 청년 요건은 만 15세 이상 34세 이하"

    calc_tax = estimate_calc_tax(salary, deps)
    cmp_rows = []
    for r in range(1, 5):
        rate, period = rule_of(when, person, r)
        if not youth_eligible:
            cmp_rows.append({"period": f"{period}년", "rate": f"{round(rate * 100)}%", "status": "대상 아님", "credit": "—"})
        elif years > period:
            cmp_rows.append({"period": f"{period}년", "rate": f"{round(rate * 100)}%", "status": "기간 종료", "credit": "—"})
        else:
            gross = calc_tax * round(rate * 100) // 100
            credit = min(gross, CAP)
            cmp_rows.append({"period": f"{period}년", "rate": f"{round(rate * 100)}%", "status": "감면 대상", "credit": fmt(credit)})

    if not youth_eligible:
        res = {"warn": "", "cmpWarn": "", "badge": "감면 대상 아님", "badgeClass": "badge badge-denied",
               "reason": reason}
        for k in INVALID_KEYS:
            res[k] = "—"
        res["cmp"] = cmp_rows
        res["cmpNote"] = cmp_note(when, person, age, years, salary)
        return res

    rate, period = rule_of(when, person, region)
    rate_pct = f"{round(rate * 100)}%"
    period_str = f"{period}년"
    res = {"warn": "", "cmpWarn": "", "reason": reason, "rate": rate_pct, "period": period_str,
           "cmp": cmp_rows, "cmpNote": cmp_note(when, person, age, years, salary)}
    if years > period:
        res.update({"badge": "감면기간 종료", "badgeClass": "badge badge-ended",
                    "yearStatus": f"감면기간 {period}년 경과({years}년차) — 감면 종료",
                    "calcTax": fmt(calc_tax), "gross": "—", "credit": "—", "total": "—",
                    "capNote": "감면기간이 종료되어 감면액이 없습니다."})
    else:
        gross = calc_tax * round(rate * 100) // 100
        credit = min(gross, CAP)
        total = credit + int(math.floor(credit * 0.1))
        if calc_tax == 0:
            cap_note = "추정 산출세액이 0원이라 감면받을 세금이 없습니다."
        elif gross > CAP:
            cap_note = "한도 2,000,000원 적용 — 한도 초과 " + fmt(gross - CAP) + "은 감면되지 않음"
        else:
            cap_note = "한도 2,000,000원 이내 — 산출세액의 " + rate_pct + " 전액 감면"
        res.update({"badge": "감면 대상", "badgeClass": "badge badge-allowed",
                    "yearStatus": f"감면기간 {period}년 · 올해 {years}년차 — 감면 대상",
                    "calcTax": fmt(calc_tax), "gross": fmt(gross), "credit": fmt(credit), "total": fmt(total),
                    "capNote": cap_note})
    when_label = "2026년 이전 취업" if when == "2026" else "2027년 이후 취업"
    person_label = "청년" if person == "youth" else "청년 외"
    region_label = "권역 무관" if when == "2026" else f"{region}권역"
    res["note"] = f"{when_label} · {person_label} · {region_label} · 감면기간 {period_str} · 감면율 {rate_pct} · 추정 산출세액 {fmt(calc_tax)}"
    return res


def cmp_note(when, person, age, years, salary):
    if when == "2026":
        return "종전(2026.12.31.까지 취업) 기준은 사업장 권역과 관계없이 청년 5년 90%, 청년 외 3년 70%입니다."
    person_label = "청년" if person == "youth" else "청년 외"
    age_part = f"·만 {age}세" if person == "youth" else ""
    return (f"같은 조건({person_label}{age_part}·취업 {years}년차·총급여 {fmt(salary)})에서 "
            f"권역별 감면기간·감면율과 연간 한도 2,000,000원 적용 결과를 비교합니다.")


CMP_KEYS = ["period", "rate", "status", "credit"]


def invalid_expected(msg):
    res = {"warn": msg, "cmpWarn": msg, "badge": "감면 대상 아님", "badgeClass": "badge badge-denied", "reason": ""}
    for k in INVALID_KEYS:
        res[k] = "—"
    res["cmp"] = [{"period": "—", "rate": "—", "status": "—", "credit": "—"} for _ in range(4)]
    res["cmpNote"] = ""
    return res


def run():
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval(BOOT)
    ctx.eval(code)
    ctx.eval(HELPERS)

    failures = []
    passed = 0

    def state():
        return json.loads(ctx.eval("__state()"))

    def check(name, cond, detail=""):
        nonlocal passed
        if cond:
            passed += 1
        else:
            failures.append(f"[FAIL] {name}: {detail}")

    def compare(tag, s, exp):
        for k in ["warn", "cmpWarn", "badge", "badgeClass", "reason", "rate", "period", "yearStatus",
                  "calcTax", "gross", "credit", "total", "capNote", "note", "cmpNote"]:
            check(f"{tag}/{k}", s[k] == exp[k], f"{s[k]!r} != {exp[k]!r}")
        for i in range(4):
            for k in CMP_KEYS:
                check(f"{tag}/cmp{i+1}/{k}", s["cmp"][i][k] == exp["cmp"][i][k],
                      f"{s['cmp'][i][k]!r} != {exp['cmp'][i][k]!r}")

    def apply(when="2027", person="youth", age="28", military="0", region="1", years="1",
              salary="40000000", deps="1"):
        ctx.eval("__reset()")
        ctx.eval(f"__set('when', {json.dumps(when)})")
        ctx.eval(f"__set('person', {json.dumps(person)})")
        ctx.eval(f"__type('age', {json.dumps(age)})")
        ctx.eval(f"__type('military', {json.dumps(military)})")
        ctx.eval(f"__set('region', {json.dumps(region)})")
        ctx.eval(f"__type('years', {json.dumps(years)})")
        ctx.eval(f"__type('salary', {json.dumps(salary)})")
        ctx.eval(f"__set('deps', {json.dumps(deps)})")

    # 1) page-load defaults: 2027 · youth · 28세 · 병역 0 · 1권역 · 1년차 · 40,000,000원 · 부양가족 1명
    s = state()
    exp = expected("2027", "youth", 28, 0, 1, 1, 40_000_000, 1)
    compare("load", s, exp)
    check("load/value-when", s["when"] == "2027", s["when"])
    check("load/value-salary", s["salary"] == "40,000,000", s["salary"])
    check("load/value-deps", s["deps"] == "1", s["deps"])
    check("load/hand-calctax", s["calcTax"] == "2,527,500원", s["calcTax"])
    check("load/hand-gross", s["gross"] == "2,274,750원", s["gross"])
    check("load/hand-credit", s["credit"] == "2,000,000원" and s["total"] == "2,200,000원", s["credit"] + " " + s["total"])
    check("load/hand-capnote", s["capNote"] == "한도 2,000,000원 적용 — 한도 초과 274,750원은 감면되지 않음", s["capNote"])
    check("load/hand-note", s["note"] == "2027년 이후 취업 · 청년 · 1권역 · 감면기간 5년 · 감면율 90% · 추정 산출세액 2,527,500원", s["note"])
    print("default:", s["badge"], s["rate"], s["period"], s["calcTax"], s["gross"], s["credit"], s["total"])

    # 2) full grid: when 2 × person 2 × region 4 × years 5 × salary 4 = 320 combos (youth 28세)
    salaries = [15_000_000, 30_000_000, 40_000_000, 60_000_000]
    for when in ("2027", "2026"):
        for person in ("youth", "other"):
            for region in (1, 2, 3, 4):
                for years in (1, 3, 5, 6, 11):
                    for salary in salaries:
                        apply(when=when, person=person, region=str(region), years=str(years), salary=str(salary))
                        s = state()
                        tag = f"w={when}/p={person}/r{region}/y{years}/s{salary}"
                        compare(tag, s, expected(when, person, 28, 0, region, years, salary, 1))
                        check(tag + "/fmt-salary", s["salary"] == f"{salary:,}", s["salary"])

    # 3) age & military boundary cases (youth)
    age_cases = [
        ("14", "0", False), ("15", "0", True), ("34", "0", True), ("35", "0", False),
        ("35", "2", True), ("40", "6", True), ("41", "6", False), ("42", "6", False), ("40", "10", True),  # 병역 10 → 6년으로 제한
        ("35", "1", True), ("36", "2", True), ("37", "2", False), ("20", "-3", True),  # 음수 병역 → 0
    ]
    for age_raw, mil_raw, ok in age_cases:
        apply(age=age_raw, military=mil_raw)
        s = state()
        tag = f"age[{age_raw}/mil{mil_raw}]"
        exp = expected("2027", "youth", int(age_raw), max(0, int(mil_raw)), 1, 1, 40_000_000, 1)
        compare(tag, s, exp)
        check(tag + "/eligible", (s["badge"] == "감면 대상") == ok, s["badge"] + " " + s["reason"])

    # 3b) 청년 외(person=other)는 나이·병역과 무관하게 대상 (나이 입력이 비어도 오류 아님)
    apply(person="other", age="", military="5")
    s = state()
    compare("other/empty-age", s, expected("2027", "other", None, 5, 1, 1, 40_000_000, 1))
    check("other/eligible", s["badge"] == "감면 대상" and s["rate"] == "70%", s["badge"] + s["rate"])

    # 4) invalid inputs
    invalid_cases = [
        {"salary": ""}, {"salary": "abc"}, {"salary": "0"}, {"salary": "-100"},
        {"years": ""}, {"years": "0"}, {"years": "abc"}, {"age": ""}, {"age": "0"}, {"age": "abc"},
    ]
    for case in invalid_cases:
        kw = {"salary": "40000000", "years": "1", "age": "28"}
        kw.update(case)
        apply(**kw)
        s = state()
        if "salary" in case:
            msg = WARN_SALARY
        elif "years" in case:
            msg = WARN_YEARS
        else:
            msg = WARN_AGE
        tag = f"invalid{case}"
        compare(tag, s, invalid_expected(msg))

    # 5) comma / '원' tolerant parsing
    apply(salary="30,000,000원")
    s = state()
    check("fmt/salary-value", s["salary"] == "30,000,000", s["salary"])
    compare("fmt/case30m", s, expected("2027", "youth", 28, 0, 1, 1, 30_000_000, 1))
    check("fmt/case30m-credit", s["calcTax"] == "1,327,500원" and s["gross"] == "1,194,750원"
          and s["credit"] == "1,194,750원" and s["total"] == "1,314,225원",
          " ".join([s["calcTax"], s["gross"], s["credit"], s["total"]]))
    check("fmt/case30m-capnote", s["capNote"] == "한도 2,000,000원 이내 — 산출세액의 90% 전액 감면", s["capNote"])

    # 6) 4권역 청년 10년차 대상 / 11년차 종료, 2권역 6년차 종료
    apply(region="4", years="10")
    s = state()
    check("r4/y10", s["badge"] == "감면 대상" and s["credit"] == "2,000,000원", s["badge"] + s["credit"])
    apply(region="4", years="11")
    s = state()
    check("r4/y11-ended", s["badge"] == "감면기간 종료" and s["credit"] == "—"
          and s["yearStatus"] == "감면기간 10년 경과(11년차) — 감면 종료", s["badge"] + " " + s["yearStatus"])
    apply(region="2", years="6")
    s = state()
    check("r2/y6-eligible", s["badge"] == "감면 대상" and s["cmp"][1]["status"] == "감면 대상", s["badge"])
    apply(region="2", years="7")
    s = state()
    check("r2/y7-ended", s["badge"] == "감면기간 종료" and s["cmp"][1]["status"] == "기간 종료"
          and s["cmp"][2]["status"] == "감면 대상" and s["cmp"][3]["status"] == "감면 대상", str(s["cmp"]))
    apply(region="1", years="5")
    s = state()
    check("r1/y5", s["badge"] == "감면 대상", s["badge"])
    apply(region="1", years="6")
    s = state()
    check("r1/y6-ended", s["badge"] == "감면기간 종료", s["badge"])

    # 7) 청년 외 권역별 감면율 (1권역 70%·2권역 75%·3권역 80%·4권역 90%)
    for region, pct in ((1, "70%"), (2, "75%"), (3, "80%"), (4, "90%")):
        apply(person="other", region=str(region), salary="30000000")
        s = state()
        check(f"other/r{region}/rate", s["rate"] == pct and s["period"] == "3년", s["rate"] + " " + s["period"])
        compare(f"other/r{region}", s, expected("2027", "other", 28, 0, region, 1, 30_000_000, 1))
    # 2권역 청년외 75%: 1,327,500 × 0.75 = 995,625
    apply(person="other", region="2", salary="30000000")
    s = state()
    check("other/r2/credit", s["credit"] == "995,625원" and s["total"] == "1,095,187원", s["credit"] + " " + s["total"])

    # 8) 종전(2026) 기준: 권역 무관 청년 5년 90% / 청년 외 3년 70%
    apply(when="2026", region="4", years="6")
    s = state()
    check("old/youth/y6-ended", s["badge"] == "감면기간 종료" and s["cmp"][3]["period"] == "5년", s["badge"])
    check("old/cmpnote", s["cmpNote"] == "종전(2026.12.31.까지 취업) 기준은 사업장 권역과 관계없이 청년 5년 90%, 청년 외 3년 70%입니다.", s["cmpNote"])
    apply(when="2026", person="other", region="4", salary="30000000")
    s = state()
    check("old/other/r4", s["rate"] == "70%" and s["credit"] == "929,250원" and s["total"] == "1,022,175원",
          s["rate"] + " " + s["credit"] + " " + s["total"])
    check("old/other/note", s["note"].startswith("2026년 이전 취업 · 청년 외 · 권역 무관"), s["note"])

    # 9) 부양가족 수·국민연금 상한/하한·산출세액 0 경계
    apply(salary="5000000")  # 소득 적음 → 산출세액 0
    s = state()
    check("zero/calcTax", s["calcTax"] == "0원" and s["credit"] == "0원" and s["total"] == "0원", s["calcTax"] + " " + s["credit"])
    check("zero/capnote", s["capNote"] == "추정 산출세액이 0원이라 감면받을 세금이 없습니다.", s["capNote"])
    apply(salary="20000000", deps="1")
    s1 = state()
    apply(salary="20000000", deps="4")
    s4 = state()
    check("deps/more-deduction", int(s4["calcTax"].replace(",", "").replace("원", "")) < int(s1["calcTax"].replace(",", "").replace("원", "")),
          s1["calcTax"] + " vs " + s4["calcTax"])
    compare("deps/4", s4, expected("2027", "youth", 28, 0, 1, 1, 20_000_000, 4))
    # 국민연금 상한(월 659만 → 월 329,500원) 확인용 고액 급여
    apply(salary="120000000")
    s = state()
    compare("high/120m", s, expected("2027", "youth", 28, 0, 1, 1, 120_000_000, 1))
    check("high/120m-cap", s["credit"] == "2,000,000원", s["credit"])

    # 10) calc button & reset
    apply(salary="50000000", region="3", years="2", deps="2")
    ctx.eval("__calc()")
    s = state()
    compare("calc/btn", s, expected("2027", "youth", 28, 0, 3, 2, 50_000_000, 2))
    ctx.eval("__reset()")
    s = state()
    compare("reset", s, expected("2027", "youth", 28, 0, 1, 1, 40_000_000, 1))
    check("reset/values", s["when"] == "2027" and s["person"] == "youth" and s["age"] == "28"
          and s["military"] == "0" and s["region"] == "1" and s["years"] == "1"
          and s["salary"] == "40,000,000" and s["deps"] == "1", str(s))
    check("reset/salary-fmt", s["salary"] == "40,000,000", s["salary"])

    # 11) static content checks in HTML (key facts & phrases)
    for phrase in [
        "중소기업 취업자 소득세 감면 계산기 2027", "청년 90%·권역별 5~10년·한도 200만원",
        "https://david7645.github.io/tax-calculator-kr/tools/sme-tax-credit-2027/",
        "조세특례제한법 제30조", "법률 제22152호", "2026.12.22", "2027.1.1", "부칙 제12조", "의안 2223419",
        "시행령 제27조", "대통령령 제36902호", "2026.12.3", "행정안전부 고시 제2026-66호", "2026.11.3",
        "2029.12.31", "200만원", "90%", "75%", "80%", "70%",
        "1권역 5년", "2권역 6년", "3권역 7년", "4권역 10년", "1권역 7년", "4권역 12년",
        "만 15세 이상 34세", "6년 차감", "제30조 제5항", "105%", "시행령 제27조 제9항", "제27조 제8항",
        "2026.12.26", "원천세과-428", "2012.8.17", "제47조", "150만원", "5.0%", "41만", "659만",
        "연봉 실수령액 계산기", "4대보험 계산기 2027", "월세 세액공제 계산기 2027",
        "국세청 「중소기업 취업자 소득세 감면 제도 안내」", "2026.12.16",
    ]:
        check(f"html[{phrase}]", phrase in html, "missing")

    print(f"\npassed {passed}, failed {len(failures)}")
    for f in failures[:80]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
