#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/unemployment-benefit/index.html 의 인라인 JS 를 quickjs 로 실행해 실업급여(구직급여) 계산을 검증한다 (2026-12-18).

DOM 은 최소 스텁으로 대체하고, 입력값을 채운 뒤 '실업급여 계산하기' 버튼(click 핸들러)을 호출해 재계산시킨다.
기대값은 파이썬에서 같은 산식(고용보험법 제45조·제46조, 시행령 제68조)으로 독립 계산해 대조한다.
"""
import html as htmllib
import json
import math
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/unemployment-benefit/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["year", "age", "disabledChk", "insuredMonths", "pay3m", "periodDays", "dailyHours",
       "go", "reset", "btnY2026", "btnY2027", "btn8", "btn4",
       "totalPay", "dailyVal", "dailyDetail", "daysVal", "daysDetail",
       "baseVal", "baseDetail", "monthVal", "monthDetail", "rows", "messages"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
  handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
var document = {
  readyState: 'complete',
  getElementById: function(id){ return __els[id] || null; },
  addEventListener: function(){}
};
var window = {};
Number.prototype.toLocaleString = function(){
  var s = String(this);
  var neg = s.charAt(0) === '-';
  if(neg) s = s.slice(1);
  var parts = s.split('.');
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + parts.join('.');
};
""".replace("__IDS__", json.dumps(IDS))

POSTLUDE = r"""
function __run(input){
  __els.year.value = input.year;
  __els.age.value = input.age;
  __els.disabledChk.checked = !!input.disabled;
  __els.insuredMonths.value = input.months;
  __els.pay3m.value = input.pay;
  __els.periodDays.value = input.days;
  __els.dailyHours.value = input.hours;
  __els.go.handlers['click'].call(__els.go);
  var strip = function(h){ return String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim(); };
  return JSON.stringify({
    total: __els.totalPay.innerHTML,
    daily: __els.dailyVal.textContent,
    dailyDetail: __els.dailyDetail.textContent,
    days: __els.daysVal.textContent,
    daysDetail: __els.daysDetail.textContent,
    base: __els.baseVal.textContent,
    baseDetail: __els.baseDetail.textContent,
    monthVal: __els.monthVal.textContent,
    rows: strip(__els.rows.innerHTML),
    msgs: strip(__els.messages.innerHTML)
  });
}
function __reset(){
  __els.year.value = '2027'; __els.age.value = '35'; __els.disabledChk.checked = false;
  __els.insuredMonths.value = '36'; __els.pay3m.value = '9,000,000';
  __els.periodDays.value = '90'; __els.dailyHours.value = '8';
  __els.reset.handlers['click'].call(__els.reset);
  return JSON.stringify({year: __els.year.value, age: __els.age.value, months: __els.insuredMonths.value,
    pay: __els.pay3m.value, days: __els.periodDays.value, hours: __els.dailyHours.value,
    total: __els.totalPay.innerHTML});
}
function __btn(id){ __els[id].handlers['click'].call(__els[id]); return JSON.stringify({
  year: __els.year.value, hours: __els.dailyHours.value, daily: __els.dailyVal.textContent}); }
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE + code + POSTLUDE)


def run(year="2027", age="35", disabled=False, months="36", pay="9,000,000", days="90", hours="8"):
    js = "__run(" + json.dumps({
        "year": str(year), "age": str(age), "disabled": disabled, "months": str(months),
        "pay": str(pay), "days": str(days), "hours": str(hours)}) + ")"
    return json.loads(ctx.eval(js))


def won(n):
    return f"{n:,}원"


def plain(s):
    return htmllib.unescape(s)


# ── 독립 계산 (같은 산식) ──────────────────────────────────────────────
MIN_WAGE = {2026: 10320, 2027: 10700}
CAP_BASE = 113500
CAP_DAILY = 68100
DUR_UNDER = [120, 150, 180, 210, 240]
DUR_OVER = [120, 180, 210, 240, 270]
BUCKET_LABEL = ["1년 미만", "1년 이상 3년 미만", "3년 이상 5년 미만", "5년 이상 10년 미만", "10년 이상"]


def bucket(months):
    if months < 12:
        return 0
    if months < 36:
        return 1
    if months < 60:
        return 2
    if months < 120:
        return 3
    return 4


def expect(year, age, disabled, months, pay, days, hours):
    base = pay / days
    capped = min(base, CAP_BASE)
    a60 = capped * 0.6
    min_daily = MIN_WAGE[year] * hours * 0.8
    if a60 < min_daily:
        daily = math.floor(min_daily + 1e-7)
        mode = "lower"
    elif base > CAP_BASE:
        daily = math.floor(a60 + 1e-7)
        mode = "upper"
    else:
        daily = math.floor(a60 + 1e-7)
        mode = "lower" if abs(a60 - min_daily) < 1e-7 else "mid"
    senior = disabled or age >= 50
    b = bucket(months)
    days_n = (DUR_OVER if senior else DUR_UNDER)[b]
    return {
        "base": base, "capped": capped, "a60": a60, "min_daily": min_daily,
        "daily": daily, "mode": mode, "senior": senior, "bucket": b,
        "days": days_n, "total": daily * days_n, "monthly": daily * 30,
    }


cases = []


def check(name, got, cond, detail=""):
    cases.append((name, bool(cond), detail or ""))
    if not cond:
        print(f"  FAIL {name} :: {detail}\n        got={json.dumps(got, ensure_ascii=False)[:600]}")


# 1) 기본값: 2027년·35세·36개월·9,000,000원·90일·8시간 → 하한 68,480원, 180일, 12,326,400원
g = run()
e = expect(2027, 35, False, 36, 9_000_000, 90, 8)
check("1 기본 1일 급여", g, g["daily"] == won(e["daily"]) == "68,480원", g["daily"])
check("1 기본 소정급여일수", g, g["days"] == "180일", g["days"])
check("1 기본 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])
check("1 기본 월환산", g, g["monthVal"] == won(e["monthly"]) == "2,054,400원", g["monthVal"])
check("1 기본 기초일액", g, g["base"] == "100,000원", g["base"])
check("1 하한 적용 표시", g, "하한액 적용" in plain(g["dailyDetail"]), plain(g["dailyDetail"]))
check("1 2027 안내", g, "2027년 이직자 기준 안내" in plain(g["msgs"]) and "68,480원" in plain(g["msgs"]), plain(g["msgs"])[:300])
check("1 일수 상세", g, "50세 미만" in g["daysDetail"] and "3년 이상 5년 미만" in g["daysDetail"], g["daysDetail"])

# 2) 2026년 같은 조건 → 하한 66,048원, 180일, 11,888,640원
g = run(year="2026")
e = expect(2026, 35, False, 36, 9_000_000, 90, 8)
check("2 2026 하한", g, g["daily"] == "66,048원", g["daily"])
check("2 2026 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])
check("2 2026 안내 없음", g, "2027년 이직자 기준 안내" not in plain(g["msgs"]), plain(g["msgs"])[:200])

# 3) 2026년·55세·120개월·12,000,000원·90일·8시간 → 상한 적용 68,100원, 270일, 18,387,000원
g = run(year="2026", age="55", months="120", pay="12,000,000")
e = expect(2026, 55, False, 120, 12_000_000, 90, 8)
check("3 상한 1일", g, g["daily"] == "68,100원", g["daily"])
check("3 상한 일수 270", g, g["days"] == "270일", g["days"])
check("3 상한 총액", g, g["total"] == f"{e['total']:,}<small>원</small>" == "18,387,000<small>원</small>", g["total"])
check("3 상한 안내", g, "상한액 적용" in plain(g["msgs"]) or "상한액 적용" in plain(g["rows"]), plain(g["msgs"])[:200])
check("3 50세 이상 표", g, "50세 이상·장애인" in g["daysDetail"], g["daysDetail"])

# 4) 2026년·45세·24개월·10,000,000원·90일·8시간 → 60% 구간(66,666원), 150일, 9,999,900원
g = run(year="2026", age="45", months="24", pay="10,000,000")
e = expect(2026, 45, False, 24, 10_000_000, 90, 8)
check("4 60% 구간 1일", g, g["daily"] == won(e["daily"]) == "66,666원", g["daily"])
check("4 60% 구간 총액", g, g["total"] == f"{e['total']:,}<small>원</small>" == "9,999,900<small>원</small>", g["total"])
check("4 60% 구간 표시", g, "기초일액 × 60%" in g["dailyDetail"], g["dailyDetail"])

# 5) 나이 경계 50세 → 50세 이상 표(3~5년 210일)
g = run(year="2026", age="50", months="36", pay="5,000,000")
e = expect(2026, 50, False, 36, 5_000_000, 90, 8)
check("5 50세 경계 일수", g, g["days"] == "210일", g["days"])
check("5 50세 경계 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])
check("5 50세 이상 안내", g, "50세 이상 및 장애인 기준 적용" in plain(g["msgs"]), plain(g["msgs"])[:200])

# 6) 나이 경계 49세 → 50세 미만 표(3~5년 180일)
g = run(year="2026", age="49", months="36", pay="5,000,000")
e = expect(2026, 49, False, 36, 5_000_000, 90, 8)
check("6 49세 경계 일수", g, g["days"] == "180일", g["days"])
check("6 49세 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])

# 7) 장애인 체크 → 나이와 무관하게 50세 이상 표
g = run(year="2026", age="30", disabled=True, months="36", pay="5,000,000")
e = expect(2026, 30, True, 36, 5_000_000, 90, 8)
check("7 장애인 일수", g, g["days"] == "210일", g["days"])
check("7 장애인 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])
check("7 장애인 안내", g, "장애인" in plain(g["msgs"]), plain(g["msgs"])[:200])

# 8) 피보험기간 경계: 11개월(120일) / 12개월(150일) / 35개월(150일) / 60개월(210일) / 119개월(210일) / 120개월(240일)
for m, want in [("11", "120일"), ("12", "150일"), ("35", "150일"), ("60", "210일"), ("119", "210일"), ("120", "240일")]:
    g = run(year="2026", age="35", months=m, pay="5,000,000")
    check(f"8 피보험기간 {m}개월 → {want}", g, g["days"] == want, g["days"])

# 9) 2027년 4시간 단시간 → 하한 = 10,700×4×80% = 34,240원, 180일, 6,163,200원
g = run(year="2027", hours="4", pay="4,000,000")
e = expect(2027, 35, False, 36, 4_000_000, 90, 4)
check("9 2027 4시간 하한", g, g["daily"] == "34,240원", g["daily"])
check("9 2027 4시간 총액", g, g["total"] == f"{e['total']:,}<small>원</small>" == "6,163,200<small>원</small>", g["total"])
check("9 2027 4시간 안내", g, "2027년 이직자 기준 안내" in plain(g["msgs"]) and "4시간 기준 하한액 34,240원" not in plain(g["msgs"]), plain(g["msgs"])[:250])

# 10) 2026년 4시간·고임금 → 상한 68,100원(상한은 시간과 무관)
g = run(year="2026", hours="4", pay="12,000,000")
e = expect(2026, 35, False, 36, 12_000_000, 90, 4)
check("10 2026 4시간 상한", g, g["daily"] == "68,100원", g["daily"])
check("10 2026 4시간 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])

# 11) 2027년 7시간 → 하한 59,920원, 60% 60,000원이 더 커서 60,000원(중간 구간)
g = run(year="2027", hours="7", pay="9,000,000")
e = expect(2027, 35, False, 36, 9_000_000, 90, 7)
check("11 2027 7시간 1일", g, g["daily"] == "60,000원", g["daily"])
check("11 2027 7시간 총액", g, g["total"] == f"{e['total']:,}<small>원</small>" == "10,800,000<small>원</small>", g["total"])

# 12) 2027년 6시간·경계 일치(60% == 하한 51,360원): 기초일액 85,600원 → 3개월 7,704,000원
g = run(year="2027", hours="6", pay="7,704,000")
e = expect(2027, 35, False, 36, 7_704_000, 90, 6)
check("12 경계 일치 1일", g, g["daily"] == "51,360원", g["daily"])
check("12 경계 일치 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])

# 13) 2027년 8시간·고임금 → 상한 68,100원 < 하한 68,480원 → 제46조②로 68,480원
g = run(year="2027", age="40", months="24", pay="15,000,000")
e = expect(2027, 40, False, 24, 15_000_000, 90, 8)
check("13 2027 역전 하한", g, g["daily"] == "68,480원", g["daily"])
check("13 2027 역전 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])

# 14) 총일수 92일 적용 (2026년·35세·36개월·9,200,000원·92일 → 기초일액 100,000원)
g = run(year="2026", days="92", pay="9,200,000")
e = expect(2026, 35, False, 36, 9_200_000, 92, 8)
check("14 92일 기초일액", g, g["base"] == "100,000원", g["base"])
check("14 92일 총액", g, g["total"] == f"{e['total']:,}<small>원</small>", g["total"])

# 15) 빈 임금 입력 → 경고
g = run(pay="")
check("15 빈 임금 경고", g, g["total"] == "-<small>원</small>" and "3개월 임금" in plain(g["msgs"]), g["msgs"][:120])

# 16) 총일수 0 → 경고
g = run(days="0")
check("16 총일수 0 경고", g, g["total"] == "-<small>원</small>" and "총일수" in plain(g["msgs"]), g["msgs"][:120])

# 17) 나이 빈 값 → 경고
g = run(age="")
check("17 나이 빈 값 경고", g, g["total"] == "-<small>원</small>" and "만 나이" in plain(g["msgs"]), g["msgs"][:120])

# 18) 피보험기간 빈 값 → 경고
g = run(months="")
check("18 피보험기간 빈 값 경고", g, g["total"] == "-<small>원</small>" and "피보험기간" in plain(g["msgs"]), g["msgs"][:120])

# 19) 초기화 버튼 → 기본값 복귀
rr = json.loads(ctx.eval("__run({\"year\":\"2026\",\"age\":\"55\",\"disabled\":true,\"months\":\"120\",\"pay\":\"12,000,000\",\"days\":\"90\",\"hours\":\"4\"}) && __reset()"))
check("19 초기화", rr, rr["year"] == "2027" and rr["age"] == "35" and rr["months"] == "36" and rr["days"] == "90" and rr["hours"] == "8" and rr["total"] == "12,326,400<small>원</small>", json.dumps(rr, ensure_ascii=False))

# 20) 칩 버튼: 2026년 / 4시간
b = json.loads(ctx.eval("__btn('btnY2026')"))
check("20 연도 칩 2026", b, b["year"] == "2026" and b["daily"] == "66,048원", json.dumps(b, ensure_ascii=False))
b = json.loads(ctx.eval("__btn('btn4')"))
check("20 시간 칩 4시간", b, b["hours"] == "4" and b["daily"] == "60,000원", json.dumps(b, ensure_ascii=False))

# 21) 표·메시지 문구에 상한/하한/대기기간 안내가 모두 들어간다
g = run(year="2026", age="45", months="24", pay="10,000,000")
check("21 대기기간 안내", g, "대기기간 7일" in plain(g["msgs"]) and "12개월" in plain(g["msgs"]), plain(g["msgs"])[-300:])
check("21 표 행 수", g, plain(g["rows"]).count("원") >= 6, plain(g["rows"])[:200])

ok = sum(1 for _, passed, _ in cases if passed)
print(f"통과 {ok}/{len(cases)}")
if ok != len(cases):
    sys.exit(1)
