#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/rent-tax-credit-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 월세 세액공제 계산을 검증한다 (2026-12-25).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 같은 산식(조세특례제한법 제95조의2, 법률 제22152호 2026.12.22. 공포·2027.1.1. 시행,
부칙 제55조: 2026년 지급분 한도 1,000만원·2027년 지급분 한도 1,400만원, 공제율 15%/총급여 5,500만원 이하 17%,
청년 17%(2027년 지급분·총급여 5,500만원 초과도), 총급여 8,000만원 초과 대상 아님, 지방소득세 10% 포함 ×1.1)으로
독립 계산해 대조한다.
"""
import json
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/rent-tax-credit-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["year", "salary", "rent", "youth", "otherIncome", "calcBtn", "resetBtn",
       "resWarn", "resBadge", "resReason", "resRate", "resBase", "resCredit", "resTotal",
       "resLimitNote", "resNote", "res26Credit", "res27Credit", "resDiff", "resCompareNote"]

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
__els.year.value = '2027';
__els.salary.value = '45000000';
__els.rent.value = '12000000';
__els.youth.checked = false;
__els.otherIncome.checked = false;
"""

HELPERS = r"""
function __set(id, val){
  var e = __els[id];
  e.value = String(val);
  var h = e.handlers['change'] || e.handlers['input'];
  if (h) h.call(e, {});
}
function __check(id, v){
  var e = __els[id];
  e.checked = !!v;
  var h = e.handlers['change'];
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
  return JSON.stringify({
    warn: __els.resWarn.textContent, badge: __els.resBadge.textContent, badgeClass: __els.resBadge.className,
    reason: __els.resReason.textContent, rate: __els.resRate.textContent, base: __els.resBase.textContent,
    credit: __els.resCredit.textContent, total: __els.resTotal.textContent,
    limitNote: __els.resLimitNote.textContent, note: __els.resNote.textContent,
    c26: __els.res26Credit.textContent, c27: __els.res27Credit.textContent, diff: __els.resDiff.textContent,
    compareNote: __els.resCompareNote.textContent,
    year: __els.year.value, salary: __els.salary.value, rent: __els.rent.value,
    youth: __els.youth.checked, otherIncome: __els.otherIncome.checked
  });
}
"""

LIMIT = {2026: 10_000_000, 2027: 14_000_000}
WARN = "총급여액과 월세액을 0보다 큰 숫자로 입력해 주세요.(예: 45,000,000 / 12,000,000)"


def fmt(n: int) -> str:
    return f"{int(n):,}원"


def ref_calc(year: int, salary, rent, youth: bool, other: bool):
    """None = 무효 입력, dict = 결과."""
    if salary <= 0 or rent <= 0:
        return None
    limit = LIMIT[year]
    if salary > 80_000_000:
        return {"eligible": False, "limit": limit}
    if salary <= 55_000_000 and not other:
        rate = 17
    elif year == 2027 and youth:
        rate = 17
    else:
        rate = 15
    base = min(rent, limit)
    credit = base * rate // 100
    total = credit + credit // 10
    return {"eligible": True, "rate": rate, "base": base, "credit": credit, "total": total, "limit": limit}


def ref_diff(c26: int, c27: int) -> str:
    d = c27 - c26
    if d > 0:
        return "+" + f"{d:,}원"
    if d < 0:
        return f"{d:,}원"
    return "0원"


def expected(year, salary, rent, youth, other):
    cur = ref_calc(year, salary, rent, youth, other)
    if cur is None:
        return {"warn": WARN, "badge": "", "badgeClass": "badge", "reason": "", "rate": "—", "base": "—",
                "credit": "—", "total": "—", "limitNote": "", "note": "",
                "c26": "—", "c27": "—", "diff": "—", "compareNote": ""}
    limit = cur["limit"]
    if not cur["eligible"]:
        return {"warn": "", "badge": "공제 대상 아님", "badgeClass": "badge ineligible",
                "reason": f"총급여 {fmt(salary)} 초과 — 총급여 8,000만원 이하 근로자만 공제 대상",
                "rate": "—", "base": "—", "credit": "—", "total": "—", "limitNote": "",
                "note": "총급여 8,000만원 초과로 공제 대상이 아닙니다.",
                "c26": "—", "c27": "—", "diff": "—",
                "compareNote": "총급여 8,000만원을 넘으면 2026·2027년 모두 공제 대상이 아닙니다."}
    if rent > limit:
        excess = rent - limit
        if year == 2026:
            limit_note = f"2026년 지급분 한도 {fmt(limit)} 초과 — 초과분 {fmt(excess)}은 공제 대상에서 제외"
        else:
            limit_note = f"한도 {fmt(limit)} 초과 — 초과분 {fmt(excess)}은 공제 대상에서 제외"
    else:
        limit_note = f"한도 {fmt(limit)} 이내 — 낸 월세 전액 반영"
    c26 = ref_calc(2026, salary, rent, youth, other)
    c27 = ref_calc(2027, salary, rent, youth, other)
    diffstr = ref_diff(c26["credit"], c27["credit"])
    return {"warn": "", "badge": "공제 대상", "badgeClass": "badge", "reason": "",
            "rate": f"{cur['rate']}%", "base": fmt(cur["base"]), "credit": fmt(cur["credit"]),
            "total": fmt(cur["total"]), "limitNote": limit_note,
            "note": f"{year}년 지급분 · 총급여 {fmt(salary)} · 공제율 {cur['rate']}% · 한도 {fmt(limit)}",
            "c26": fmt(c26["credit"]), "c27": fmt(c27["credit"]), "diff": diffstr,
            "compareNote": (f"총급여 {fmt(salary)}·월세 {fmt(rent)} → "
                            f"2026년 {fmt(c26['credit'])} → 2027년 {fmt(c27['credit'])} ({diffstr}). "
                            f"2026년은 한도 1,000만원, 2027년은 한도 1,400만원 적용.")}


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
        for k in ["warn", "badge", "badgeClass", "reason", "rate", "base", "credit", "total",
                  "limitNote", "note", "c26", "c27", "diff", "compareNote"]:
            check(f"{tag}/{k}", s[k] == exp[k], f"{s[k]!r} != {exp[k]!r}")

    # 1) page-load defaults: 2027년 · 총급여 45,000,000 · 월세 12,000,000 · 비청년
    s = state()
    exp = expected(2027, 45_000_000, 12_000_000, False, False)
    compare("load", s, exp)
    check("load/value-year", s["year"] == "2027", s["year"])
    check("load/value-salary", s["salary"] == "45000000", s["salary"])
    check("load/value-rent", s["rent"] == "12000000", s["rent"])
    check("load/hand-credit", s["credit"] == "2,040,000원" and s["total"] == "2,244,000원", s["credit"])
    check("load/hand-cmp", s["c26"] == "1,700,000원" and s["diff"] == "+340,000원", s["c26"] + s["diff"])
    print("default:", s["badge"], s["rate"], s["base"], s["credit"], s["total"], "|", s["diff"])

    # 2) full grid: year 2 x salary 6 x rent 5 x youth 2 x otherIncome 2 = 240 combos
    salaries = [30_000_000, 45_000_000, 55_000_000, 55_000_001, 60_000_000, 80_000_000, 80_000_001]
    rents = [6_000_000, 10_000_000, 12_000_000, 14_000_000, 15_000_000]
    for year in (2026, 2027):
        for salary in salaries:
            for rent in rents:
                for youth in (False, True):
                    for other in (False, True):
                        ctx.eval("__reset()")
                        ctx.eval(f"__set('year', '{year}')")
                        ctx.eval(f"__type('salary', '{salary}')")
                        ctx.eval(f"__type('rent', '{rent}')")
                        ctx.eval(f"__check('youth', {'true' if youth else 'false'})")
                        ctx.eval(f"__check('otherIncome', {'true' if other else 'false'})")
                        s = state()
                        tag = f"y{year}/s{salary}/r{rent}/y{int(youth)}o{int(other)}"
                        compare(tag, s, expected(year, salary, rent, youth, other))
                        # comma formatting of typed numeric inputs
                        check(tag + "/fmt-salary", s["salary"] == f"{salary:,}", s["salary"])
                        check(tag + "/fmt-rent", s["rent"] == f"{rent:,}", s["rent"])

    # 3) input formatting & comma-tolerant parsing
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '60000000')")
    ctx.eval("__type('rent', '12,000,000원')")
    s = state()
    check("fmt/salary", s["salary"] == "60,000,000", s["salary"])
    check("fmt/rent", s["rent"] == "12,000,000", s["rent"])
    exp = expected(2027, 60_000_000, 12_000_000, False, False)
    compare("fmt/case", s, exp)
    check("fmt/rate15", s["rate"] == "15%" and s["credit"] == "1,800,000원" and s["diff"] == "+300,000원",
          s["rate"] + s["credit"] + s["diff"])

    # 4) invalid inputs
    for sal_raw, rent_raw in [("", "12000000"), ("abc", "12000000"), ("0", "12000000"), ("45000000", ""),
                              ("45000000", "abc"), ("45000000", "0"), ("-100", "12000000"),
                              ("45000000", "-5000000")]:
        ctx.eval("__reset()")
        ctx.eval(f"__type('salary', {json.dumps(sal_raw)})")
        ctx.eval(f"__type('rent', {json.dumps(rent_raw)})")
        s = state()
        tag = f"invalid[{sal_raw!r},{rent_raw!r}]"
        check(tag + "/warn", s["warn"] == WARN, s["warn"])
        for k in ["badge", "reason", "limitNote", "note", "compareNote"]:
            check(f"{tag}/{k}", s[k] == "", f"{s[k]!r}")
        for k in ["rate", "base", "credit", "total", "c26", "c27", "diff"]:
            check(f"{tag}/{k}", s[k] == "—", s[k])

    # 5) youth / otherIncome / boundaries hand checks
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '60000000')")
    ctx.eval("__check('youth', true)")
    s = state()
    check("youth27/rate", s["rate"] == "17%" and s["credit"] == "2,040,000원", s["rate"] + s["credit"])
    check("youth27/c26", s["c26"] == "1,500,000원" and s["diff"] == "+540,000원", s["c26"] + s["diff"])
    ctx.eval("__check('youth', false)")
    ctx.eval("__check('otherIncome', true)")
    ctx.eval("__type('salary', '45000000')")
    s = state()
    check("other/rate", s["rate"] == "15%" and s["credit"] == "1,800,000원", s["rate"] + s["credit"])
    ctx.eval("__check('youth', true)")
    s = state()
    check("other+youth/rate", s["rate"] == "17%" and s["credit"] == "2,040,000원", s["rate"] + s["credit"])
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '80000000')")
    s = state()
    check("boundary/80m", s["badge"] == "공제 대상" and s["rate"] == "15%", s["badge"] + s["rate"])
    ctx.eval("__type('salary', '80000001')")
    s = state()
    check("boundary/80m+1", s["badge"] == "공제 대상 아님" and s["reason"] == "총급여 80,000,001원 초과 — 총급여 8,000만원 이하 근로자만 공제 대상", s["reason"])
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '55000000')")
    s = state()
    check("boundary/55m", s["rate"] == "17%", s["rate"])
    ctx.eval("__type('salary', '55000001')")
    s = state()
    check("boundary/55m+1", s["rate"] == "15%", s["rate"])
    ctx.eval("__reset()")
    ctx.eval("__type('rent', '14000000')")
    s = state()
    check("boundary/14m", s["limitNote"] == "한도 14,000,000원 이내 — 낸 월세 전액 반영", s["limitNote"])
    ctx.eval("__type('rent', '15000000')")
    s = state()
    check("boundary/15m", s["base"] == "14,000,000원" and s["credit"] == "2,380,000원" and s["total"] == "2,618,000원", s["credit"])
    check("boundary/15m-note", s["limitNote"] == "한도 14,000,000원 초과 — 초과분 1,000,000원은 공제 대상에서 제외", s["limitNote"])
    ctx.eval("__set('year', '2026')")
    s = state()
    check("boundary/2026-note", s["limitNote"] == "2026년 지급분 한도 10,000,000원 초과 — 초과분 5,000,000원은 공제 대상에서 제외", s["limitNote"])

    # 6) calc button & reset
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '70000000')")
    ctx.eval("__check('youth', true)")
    ctx.eval("__type('rent', '15000000')")
    # change inputs without triggering calculate? reset then compute
    ctx.eval("__calc()")
    s = state()
    exp = expected(2027, 70_000_000, 15_000_000, True, False)
    compare("calc", s, exp)
    ctx.eval("__reset()")
    s = state()
    exp = expected(2027, 45_000_000, 12_000_000, False, False)
    compare("reset", s, exp)
    check("reset/values", s["year"] == "2027" and s["salary"] == "45,000,000" and s["rent"] == "12,000,000"
          and s["youth"] is False and s["otherIncome"] is False, str(s))

    # 7) static content checks in HTML (key facts & phrases)
    for phrase in [
        "월세 세액공제 계산기 2027", "한도 1,400만원·공제율 15~17%·청년 17%",
        "https://david7645.github.io/tax-calculator-kr/tools/rent-tax-credit-2027/",
        "조세특례제한법 제95조의2", "법률 제22152호", "2026.12.22", "2027.1.1", "부칙 제55조", "의안 2223419",
        "제95조의2 제2항", "제122조의3", "시행령 제95조", "대통령령 제36902호", "2026.12.3",
        "1,400만원", "1,000만원", "238만원", "261만 8,000원", "210만원", "231만원",
        "8,000만원", "5,500만원", "4,500만원", "7,000만원", "4억원", "85㎡", "100㎡",
        "2027.1.15.", "1.14.", "1.19.", "3.10.", "4.9.", "2026.12.25",
        "연말정산 절세 계산기", "연봉 실수령액 계산기", "4대보험 계산기 2027",
        "국세청 월세액 세액공제 안내", "기획재정부 2026년 세법개정안",
    ]:
        check(f"html[{phrase}]", phrase in html, "missing")

    print(f"\npassed {passed}, failed {len(failures)}")
    for f in failures[:80]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
