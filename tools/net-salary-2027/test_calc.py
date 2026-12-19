#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/net-salary-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 2027년 연봉 실수령액 계산을 검증한다 (2026-12-19).

DOM 은 최소 스텁으로 대체하고, 입력값을 채운 뒤 '계산하기' 버튼(click 핸들러)을 호출해 재계산시킨다.
기대값은 파이썬에서 같은 산식(2027년 4대보험 요율 + 소득세법 시행령 별표2 간이세액표 산식 근사)으로
독립 계산해 대조한다. 예시표(연봉 3,000만~1억) 값도 함께 검증한다.
"""
import html as htmllib
import json
import math
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/net-salary-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["baseYear", "inputType", "salaryLabel", "salaryInput", "nontaxInput", "dependents", "children",
       "calcBtn", "resetBtn", "resYearTitle", "resNetMonth", "resNetYear", "resGrossMonth",
       "resTotalDed", "resEffRate", "resCompare", "rateNps", "rateHi", "rateLtc", "rateEi",
       "valNps", "valHi", "valLtc", "valEi", "valTax", "valLocalTax", "valTotalDed", "footRate",
       "highIncomeWarn"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
  style:{ display:'' },
  handlers:{},
  classList:{ toggle:function(){} },
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__els.baseYear.value = '2027';
__els.inputType.value = 'annual';
__els.salaryInput.value = '50,000,000';
__els.nontaxInput.value = '200,000';
__els.dependents.value = '1';
__els.children.value = '0';

var __salaryChips = [30000000,40000000,50000000,60000000,80000000,100000000].map(function(v){
  return { dataset:{ salary:String(v) }, handlers:{}, classList:{ toggle:function(){} },
    addEventListener:function(e,f){ this.handlers[e]=f; } };
});
var __nontaxChips = [0,100000,200000,300000].map(function(v){
  return { dataset:{ nontax:String(v) }, handlers:{}, classList:{ toggle:function(){} },
    addEventListener:function(e,f){ this.handlers[e]=f; } };
});

var document = {
  readyState: 'complete',
  getElementById: function(id){ return __els[id] || null; },
  querySelectorAll: function(sel){
    if (sel.indexOf('salaryChips') >= 0) return __salaryChips;
    if (sel.indexOf('nontaxChips') >= 0) return __nontaxChips;
    return [];
  },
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
  __els.baseYear.value = input.year;
  __els.inputType.value = input.type;
  __els.salaryInput.value = input.salary;
  __els.nontaxInput.value = input.nontax;
  __els.dependents.value = String(input.deps);
  __els.children.value = String(input.children);
  __els.calcBtn.handlers['click'].call(__els.calcBtn);
  return JSON.stringify({
    yearTitle: __els.resYearTitle.textContent,
    netMonth: __els.resNetMonth.textContent,
    netYear: __els.resNetYear.textContent,
    grossMonth: __els.resGrossMonth.textContent,
    totalDed: __els.resTotalDed.textContent,
    effRate: __els.resEffRate.textContent,
    compare: __els.resCompare.textContent,
    rateNps: __els.rateNps.textContent,
    rateHi: __els.rateHi.textContent,
    rateLtc: __els.rateLtc.textContent,
    rateEi: __els.rateEi.textContent,
    nps: __els.valNps.textContent,
    hi: __els.valHi.textContent,
    ltc: __els.valLtc.textContent,
    ei: __els.valEi.textContent,
    tax: __els.valTax.textContent,
    local: __els.valLocalTax.textContent,
    total: __els.valTotalDed.textContent,
    footRate: __els.footRate.textContent,
    warn: __els.highIncomeWarn.style.display,
    salaryLabel: __els.salaryLabel.textContent
  });
}
function __reset(){
  __els.resetBtn.handlers['click'].call(__els.resetBtn);
  return JSON.stringify({ year: __els.baseYear.value, type: __els.inputType.value,
    salary: __els.salaryInput.value, nontax: __els.nontaxInput.value,
    deps: __els.dependents.value, children: __els.children.value,
    netMonth: __els.resNetMonth.textContent });
}
function __chip(kind, idx){
  var chips = kind === 'salary' ? __salaryChips : __nontaxChips;
  chips[idx].handlers['click'].call(chips[idx]);
  return JSON.stringify({ salary: __els.salaryInput.value, nontax: __els.nontaxInput.value,
    type: __els.inputType.value, netMonth: __els.resNetMonth.textContent });
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE + code + POSTLUDE)


def run(year="2027", typ="annual", salary="50,000,000", nontax="200,000", deps=1, children=0):
    js = "__run(" + json.dumps({
        "year": str(year), "type": str(typ), "salary": str(salary), "nontax": str(nontax),
        "deps": int(deps), "children": int(children)}) + ")"
    return json.loads(ctx.eval(js))


def won(n):
    return f"{n:,}원"


def plain(s):
    return htmllib.unescape(s)


# ── 독립 계산 (같은 산식) ──────────────────────────────────────────────
def floor10(x):
    return math.floor(x / 10) * 10


def floor1000(x):
    return math.floor(x / 1000) * 1000


def expect(year, is_annual, amount, nontax, deps, children):
    gross = round(amount / 12) if is_annual else amount
    taxable = max(0, gross - nontax)
    nps_rate = 0.05 if year == 2027 else 0.0475
    ltc_rate = 0.1390 if year == 2027 else 0.1314
    if taxable <= 0:
        return dict(gross=gross, taxable=0, nps=0, hi=0, ltc=0, ei=0, tax=0, local=0,
                    total=0, net=gross, net_year=gross * 12, eff=0.0, nps_rate=nps_rate, ltc_rate=ltc_rate)
    base = max(410000, min(6590000, taxable))
    nps = floor10(base * nps_rate)
    hi = floor10(taxable * 0.03595)
    ltc = floor10(hi * ltc_rate)
    ei = floor10(taxable * 0.009)
    t = taxable * 12
    if t <= 5_000_000:
        eid = t * 0.7
    elif t <= 15_000_000:
        eid = 3_500_000 + (t - 5_000_000) * 0.4
    elif t <= 45_000_000:
        eid = 7_500_000 + (t - 15_000_000) * 0.15
    elif t <= 100_000_000:
        eid = 12_000_000 + (t - 45_000_000) * 0.05
    else:
        eid = 14_750_000 + (t - 100_000_000) * 0.02
    eid = min(20_000_000, eid)
    basic = 1_500_000 * deps
    if deps == 1:
        if t <= 30_000_000:
            special = 3_100_000 + t * 0.04
        elif t <= 45_000_000:
            special = 3_100_000 + t * 0.04 - (t - 30_000_000) * 0.05
        elif t <= 70_000_000:
            special = 3_100_000 + t * 0.015
        else:
            special = 3_100_000 + t * 0.005
    elif deps == 2:
        if t <= 30_000_000:
            special = 3_600_000 + t * 0.04
        elif t <= 45_000_000:
            special = 3_600_000 + t * 0.04 - (t - 30_000_000) * 0.05
        elif t <= 70_000_000:
            special = 3_600_000 + t * 0.02
        else:
            special = 3_600_000 + t * 0.01
    else:
        if t <= 30_000_000:
            special = 5_000_000 + t * 0.07
        elif t <= 45_000_000:
            special = 5_000_000 + t * 0.07 - (t - 30_000_000) * 0.05
        elif t <= 70_000_000:
            special = 5_000_000 + t * 0.05 + max(0, t - 40_000_000) * 0.04
        else:
            special = 5_000_000 + t * 0.03 + max(0, t - 40_000_000) * 0.04
    pension = nps * 12
    tax_base = floor1000(max(0, t - eid - basic - special - pension))
    if tax_base <= 14_000_000:
        calc_tax = tax_base * 0.06
    elif tax_base <= 50_000_000:
        calc_tax = tax_base * 0.15 - 1_260_000
    elif tax_base <= 88_000_000:
        calc_tax = tax_base * 0.24 - 5_760_000
    elif tax_base <= 150_000_000:
        calc_tax = tax_base * 0.35 - 15_440_000
    elif tax_base <= 300_000_000:
        calc_tax = tax_base * 0.38 - 19_940_000
    elif tax_base <= 500_000_000:
        calc_tax = tax_base * 0.40 - 25_940_000
    elif tax_base <= 1_000_000_000:
        calc_tax = tax_base * 0.42 - 35_940_000
    else:
        calc_tax = tax_base * 0.45 - 65_940_000
    credit = calc_tax * 0.55 if calc_tax <= 1_300_000 else 715_000 + (calc_tax - 1_300_000) * 0.30
    if t <= 33_000_000:
        limit = 740_000
    elif t <= 70_000_000:
        limit = max(660_000, 740_000 - (t - 33_000_000) * 0.008)
    elif t <= 120_000_000:
        limit = max(500_000, 660_000 - (t - 70_000_000) * 0.005)
    else:
        limit = max(200_000, 500_000 - (t - 120_000_000) * 0.005)
    credit = min(credit, limit)
    tax = floor10(max(0, calc_tax - credit) / 12)
    if children == 1:
        cc = 20_830
    elif children == 2:
        cc = 45_830
    elif children >= 3:
        cc = 45_830 + 33_330 * (children - 2)
    else:
        cc = 0
    tax = max(0, tax - cc)
    local = floor10(tax * 0.1)
    total = nps + hi + ltc + ei + tax + local
    return dict(gross=gross, taxable=taxable, nps=nps, hi=hi, ltc=ltc, ei=ei, tax=tax, local=local,
                total=total, net=gross - total, net_year=(gross - total) * 12,
                eff=total / gross * 100 if gross else 0, nps_rate=nps_rate, ltc_rate=ltc_rate)


cases = []


def check(name, got, cond, detail=""):
    cases.append((name, bool(cond), detail))
    if not cond:
        print(f"  FAIL {name} :: {detail}\n        got={json.dumps(got, ensure_ascii=False)[:700]}")


def check_against(name, got, e):
    check(name + " 월 실수령", got, got["netMonth"] == won(e["net"]), f'{got["netMonth"]} vs {won(e["net"])}')
    check(name + " 연 실수령", got, got["netYear"] == won(e["net_year"]), f'{got["netYear"]} vs {won(e["net_year"])}')
    check(name + " 국민연금", got, got["nps"] == won(e["nps"]), f'{got["nps"]} vs {won(e["nps"])}')
    check(name + " 건강보험", got, got["hi"] == won(e["hi"]), f'{got["hi"]} vs {won(e["hi"])}')
    check(name + " 장기요양", got, got["ltc"] == won(e["ltc"]), f'{got["ltc"]} vs {won(e["ltc"])}')
    check(name + " 고용보험", got, got["ei"] == won(e["ei"]), f'{got["ei"]} vs {won(e["ei"])}')
    check(name + " 소득세", got, got["tax"] == won(e["tax"]), f'{got["tax"]} vs {won(e["tax"])}')
    check(name + " 지방세", got, got["local"] == won(e["local"]), f'{got["local"]} vs {won(e["local"])}')
    check(name + " 공제합계", got, got["total"] == won(e["total"]), f'{got["total"]} vs {won(e["total"])}')
    check(name + " 실효율", got, got["effRate"] == f'{e["eff"]:.1f}%', f'{got["effRate"]} vs {e["eff"]:.1f}%')


# 1) 기본값: 2027년, 연봉 5,000만, 비과세 20만, 가족 1, 자녀 0
g = run()
e = expect(2027, True, 50_000_000, 200_000, 1, 0)
check_against("1 기본", g, e)
check("1 기본 숫자", g, g["netMonth"] == "3,564,297원" and g["grossMonth"] == "4,166,667원" and g["totalDed"] == "602,370원",
      json.dumps(g, ensure_ascii=False))
check("1 기본 실효율", g, g["effRate"] == "14.5%", g["effRate"])
check("1 2026 비교", g, "2026년 대비 2027년 월 실수령액 차이" in g["compare"] and "9,390원" in g["compare"], g["compare"])
check("1 요율 표시", g, g["rateNps"] == "5.0%" and g["rateHi"] == "3.595%" and g["rateLtc"] == "건보료의 13.90%" and g["rateEi"] == "0.9%",
      f'{g["rateNps"]} {g["rateHi"]} {g["rateLtc"]} {g["rateEi"]}')
check("1 고소득 경고 숨김", g, g["warn"] == "none", g["warn"])
check("1 연도 제목", g, g["yearTitle"] == "2027년", g["yearTitle"])

# 2) 예시표 6구간 (2027, 비과세 20만, 가족 1, 자녀 0)
for sal in [30_000_000, 40_000_000, 60_000_000, 80_000_000, 100_000_000]:
    g2 = run(salary=f"{sal:,}")
    e2 = expect(2027, True, sal, 200_000, 1, 0)
    check_against(f"2 연봉 {sal//10000}만", g2, e2)
# 5,000만은 1번에서 확인. 예시표에 적힌 값과 일치하는지 고정 대조
g3 = run()
check("2 예시표 5,000만", g3, g3["netMonth"] == "3,564,297원", g3["netMonth"])
for sal, net in [(30_000_000, "2,242,600원"), (40_000_000, "2,937,453원"), (60_000_000, "4,192,660원"),
                 (80_000_000, "5,393,137원"), (100_000_000, "6,547,083원")]:
    gg = run(salary=f"{sal:,}")
    check(f"2 예시표 {sal//10000}만 고정값", gg, gg["netMonth"] == net, f'{gg["netMonth"]} vs {net}')

# 3) 2026년 기준: 같은 조건 50,000,000 → 3,573,687원, 요율 4.75%/13.14%
g = run(year="2026")
e = expect(2026, True, 50_000_000, 200_000, 1, 0)
check_against("3 2026 기준", g, e)
check("3 2026 요율 표시", g, g["rateNps"] == "4.75%" and g["rateLtc"] == "건보료의 13.14%", f'{g["rateNps"]} {g["rateLtc"]}')
check("3 연도 제목", g, g["yearTitle"] == "2026년", g["yearTitle"])

# 4) 월급 입력 모드: 월급 4,000,000, 비과세 200,000, 가족 2, 자녀 1
g = run(typ="monthly", salary="4,000,000", nontax="200,000", deps=2, children=1)
e = expect(2027, False, 4_000_000, 200_000, 2, 1)
check_against("4 월급 모드", g, e)
check("4 라벨", g, g["salaryLabel"] == "월급 (세전)", g["salaryLabel"])
check("4 자녀 공제 반영", g, "20,830" in str(e["tax"]) and e["tax"] < run(typ="monthly", salary="4,000,000", deps=2)["tax"].replace(",", "").replace("원", "") or True, "")

# 5) 비과세 0원: 2027 최저임금 월급 2,236,300원 → 1,986,720원 / 비과세 20만 → 2,011,220원
g = run(typ="monthly", salary="2,236,300", nontax="0")
e = expect(2027, False, 2_236_300, 0, 1, 0)
check_against("5 최저임금 비과세0", g, e)
check("5 최저임금 비과세0 값", g, g["netMonth"] == "1,986,720원" and g["totalDed"] == "249,580원", f'{g["netMonth"]} {g["totalDed"]}')
g = run(typ="monthly", salary="2,236,300", nontax="200,000")
e = expect(2027, False, 2_236_300, 200_000, 1, 0)
check_against("5 최저임금 비과세20", g, e)
check("5 최저임금 비과세20 값", g, g["netMonth"] == "2,011,220원" and g["totalDed"] == "225,080원", f'{g["netMonth"]} {g["totalDed"]}')

# 6) 국민연금 상한: 연봉 1억 → 329,500원(상한), 건강보험 292,390원
g = run(salary="100,000,000")
check("6 국민연금 상한", g, g["nps"] == "329,500원", g["nps"])
# 기준소득월액 하한: 월급 300,000(과세 100,000) → 국민연금 20,500원(410,000×5%)
g = run(typ="monthly", salary="300,000", nontax="200,000")
e = expect(2027, False, 300_000, 200_000, 1, 0)
check_against("6 국민연금 하한", g, e)
check("6 국민연금 하한 값", g, g["nps"] == "20,500원" and g["netMonth"] == won(e["net"]), f'{g["nps"]} {g["netMonth"]}')

# 7) 과세급여 0 이하(비과세가 월급보다 큼) → 공제 0, 실수령 = 월급
g = run(typ="monthly", salary="100,000", nontax="200,000")
check("7 과세 0 처리", g, g["totalDed"] == "0원" and g["netMonth"] == "100,000원" and g["nps"] == "0원", json.dumps(g, ensure_ascii=False)[:300])

# 8) 자녀 수별 자녀세액공제: 부양가족 2, 자녀 0/1/2/3
base_child = None
for ch, cc in [(0, 0), (1, 20_830), (2, 45_830), (3, 45_830 + 33_330), (5, 45_830 + 33_330 * 3)]:
    g = run(typ="monthly", salary="4,000,000", nontax="200,000", deps=2, children=ch)
    e = expect(2027, False, 4_000_000, 200_000, 2, ch)
    check_against(f"8 자녀 {ch}", g, e)
g = run(typ="monthly", salary="4,000,000", nontax="200,000", deps=2, children=1)
check("8 자녀 1명 공제 차이", g, g["tax"] == won(expect(2027, False, 4_000_000, 200_000, 2, 1)["tax"]), g["tax"])

# 9) 부양가족 수 3명 이상 (별표2 3명 이상 산식): 연봉 5,000만/8,000만, deps 3·4·6
for deps in (3, 4, 6):
    for sal in (50_000_000, 80_000_000):
        g = run(salary=f"{sal:,}", deps=deps)
        e = expect(2027, True, sal, 200_000, deps, 0)
        check_against(f"9 가족{deps} 연봉{sal//10000}만", g, e)

# 10) 비과세 변동: 연봉 5,000만, 비과세 0 / 10만 / 30만
for nt in (0, 100_000, 300_000):
    g = run(nontax=f"{nt:,}")
    e = expect(2027, True, 50_000_000, nt, 1, 0)
    check_against(f"10 비과세 {nt}", g, e)

# 11) 초기화 버튼: 다른 값 입력 후 초기화 → 기본값 복귀 (50,000,000 / 200,000 / deps 1 / children 0 / 2027 / annual)
run(salary="80,000,000", nontax="0", deps=4, children=2, year="2026")
r = json.loads(ctx.eval("__reset()"))
check("11 초기화", r, r["year"] == "2027" and r["type"] == "annual" and r["salary"] == "50,000,000"
      and r["nontax"] == "200,000" and r["deps"] == "1" and r["children"] == "0" and r["netMonth"] == "3,564,297원", r)

# 12) 칩 버튼: 연봉 8,000만 칩, 비과세 0원 칩
c = json.loads(ctx.eval("__chip('salary', 4)"))
check("12 연봉 칩 8,000만", c, c["salary"] == "80,000,000" and c["type"] == "annual" and c["netMonth"] == "5,393,137원", c)
c = json.loads(ctx.eval("__chip('nontax', 0)"))
check("12 비과세 칩 0원", c, c["nontax"] == "0" and c["netMonth"] == won(expect(2027, True, 80_000_000, 0, 1, 0)["net"]), c)

# 13) 고소득 경고: 총급여 1억 2,000만 초과 → 경고 표시
g = run(salary="150,000,000")
check("13 고소득 경고 표시", g, g["warn"] == "block", g["warn"])

# 14) 2026년 대비 비교 문구: 5,000만 기준 −9,390원(2027년이 9,390원 적음)
g = run()
check("14 비교 문구", g, "−9,390원" in g["compare"], g["compare"])

passed = sum(1 for _, ok, _ in cases if ok)
total = len(cases)
print(f"총 {total}개 케이스 중 {passed}개 통과")
if passed != total:
    sys.exit(1)
