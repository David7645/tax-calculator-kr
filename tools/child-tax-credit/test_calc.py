#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/child-tax-credit/index.html 의 인라인 JS 를 quickjs 로 실행해 자녀세액공제 계산을 검증한다 (2026-12-23).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 같은 산식(소득세법 제59조의2: 1명 25만·2명 55만·3명 이상 55만+1명당 40만,
출산·입양 세액공제 첫째 30만·둘째 50만·셋째 이상 70만, 지방소득세 포함 ×1.1, 산출세액 한도,
2026년 귀속 대상 나이 9세 이상 = 2006~2016년생·2017년생 제외)으로 독립 계산해 대조한다.
"""
import json
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/child-tax-credit/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["eligibleChildren", "birthFirst", "birthSecond", "birthThird", "taxBefore", "birthYear",
       "resBase", "resBaseDetail", "resBirth", "resTotal", "resApplied", "resSaving", "resNote", "resCapNote",
       "resYearVerdict", "resYearNote", "calcBtn", "resetBtn"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'', className:'',
  style:{ display:'' }, handlers:{}, options:[],
  appendChild:function(o){ this.options.push(o); },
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
  createElement: function(tag){ return { tagName:tag, value:'', textContent:'', selected:false }; },
  addEventListener: function(){}
};
var window = {};
""".replace("__IDS__", json.dumps(IDS))

BOOT = r"""
__els.eligibleChildren.value = '2';
__els.birthFirst.checked = false;
__els.birthSecond.checked = false;
__els.birthThird.value = '0';
__els.taxBefore.value = '';
__els.birthYear.value = '2015';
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
    base: __els.resBase.textContent, baseDetail: __els.resBaseDetail.textContent,
    birth: __els.resBirth.textContent, total: __els.resTotal.textContent,
    applied: __els.resApplied.textContent, saving: __els.resSaving.textContent,
    note: __els.resNote.textContent, capNote: __els.resCapNote.textContent,
    verdict: __els.resYearVerdict.textContent, yearNote: __els.resYearNote.textContent,
    verdictClass: __els.resYearVerdict.className,
    birthYearOptions: __els.birthYear.options.length,
    eligibleChildren: __els.eligibleChildren.value, birthThird: __els.birthThird.value,
    taxBefore: __els.taxBefore.value, birthYear: __els.birthYear.value,
    birthFirst: __els.birthFirst.checked, birthSecond: __els.birthSecond.checked
  });
}
"""


def fmt(n: int) -> str:
    return f"{int(n):,}원"


def ref_base(count: int) -> int:
    if count <= 0:
        return 0
    if count == 1:
        return 250000
    if count == 2:
        return 550000
    return 550000 + 400000 * (count - 2)


def ref_birth(first: bool, second: bool, third: int) -> int:
    return (300000 if first else 0) + (500000 if second else 0) + third * 700000


def ref_detail(count: int) -> str:
    if count <= 0:
        return "대상 자녀 없음"
    if count == 1:
        return "자녀 1명 → 연 25만원"
    if count == 2:
        return "자녀 2명 → 연 55만원"
    extra = count - 2
    return f"자녀 {count}명 → 55만원 + 40만원×{extra} = {(550000 + 400000 * extra) // 10000}만원"


def ref_note(count: int, first: bool, second: bool, third: int) -> str:
    parts = []
    if first:
        parts.append("첫째 30만원")
    if second:
        parts.append("둘째 50만원")
    if third > 0:
        parts.append(f"셋째 이상 {third}명")
    birth_text = f"출산·입양 공제({', '.join(parts)})" if parts else "출산·입양 공제 없음"
    return f"자녀 {count}명 기준 · {birth_text}"


def ref_cap_note(tax_str: str, total: int):
    s = tax_str.strip()
    if s == "":
        return None
    cleaned = re.sub(r"[,\s원]", "", s)
    if not cleaned or not re.fullmatch(r"\d+", cleaned):
        return "산출세액은 숫자로 입력해 주세요."
    tax = int(cleaned)
    applied = min(total, tax)
    if applied < total:
        return f"산출세액 한도로 실제 적용 공제액이 {fmt(applied)}으로 제한됩니다."
    return "산출세액 한도 내로 전액 적용됩니다."


def ref_applied(tax_str: str, total: int) -> int:
    s = tax_str.strip()
    cleaned = re.sub(r"[,\s원]", "", s)
    if s != "" and cleaned and re.fullmatch(r"\d+", cleaned):
        return min(total, int(cleaned))
    return total


def ref_year(year: int):
    if 2006 <= year <= 2016:
        return ("대상", "2026년 귀속 자녀세액공제 대상입니다(9세 이상·20세 이하). 2027년 귀속 기준(10세 이상)도 대상입니다.", "verdict-pill is-ok")
    if year == 2017:
        return ("대상 아님", "2017년생은 소득세법 부칙 제2조 제3항에 따라 2026년 귀속 경과기준(9세 이상)에서 제외됩니다.", "verdict-pill is-no")
    if 2018 <= year <= 2026:
        return ("대상 아님", "2026년 귀속 기준(9세 이상)에 미달합니다. 2027년 귀속은 10세 이상(2016년생까지)이 대상입니다.", "verdict-pill is-no")
    return ("대상 아님", "20세 초과로 기본공제 대상(2006.1.1. 이후 출생)이 아닙니다.", "verdict-pill is-no")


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

    # 1) page-load defaults: 2명 · 출산 없음 · 산출세액 없음 · 2015년생
    s = state()
    check("load/base", s["base"] == "550,000원", s["base"])
    check("load/baseDetail", s["baseDetail"] == "자녀 2명 → 연 55만원", s["baseDetail"])
    check("load/birth", s["birth"] == "0원", s["birth"])
    check("load/total", s["total"] == "550,000원", s["total"])
    check("load/applied", s["applied"] == "550,000원", s["applied"])
    check("load/saving", s["saving"] == "605,000원", s["saving"])
    check("load/note", s["note"] == "자녀 2명 기준 · 출산·입양 공제 없음", s["note"])
    check("load/capNote", s["capNote"] == "산출세액을 입력하면 공제 한도(산출세액 한도)를 반영합니다.", s["capNote"])
    check("load/birthYearOptions", s["birthYearOptions"] == 27, s["birthYearOptions"])
    check("load/verdict", s["verdict"] == "대상" and s["verdictClass"] == "verdict-pill is-ok", s["verdict"])
    check("load/yearNote", s["yearNote"] == ref_year(2015)[1], s["yearNote"])
    print("default:", s["total"], "|", s["saving"], "|", s["verdict"], "|", s["yearNote"][:40])

    # 2) card 1 grid: eligible children 0..6 x birth combinations
    combos = [(False, False, 0), (True, False, 0), (False, True, 0), (True, True, 0),
              (False, False, 1), (False, False, 2), (False, False, 3), (True, True, 2), (True, True, 3)]
    for count in range(0, 7):
        for first, second, third in combos:
            ctx.eval("__reset()")
            ctx.eval(f"__set('eligibleChildren', '{count}')")
            ctx.eval(f"__check('birthFirst', {'true' if first else 'false'})")
            ctx.eval(f"__check('birthSecond', {'true' if second else 'false'})")
            ctx.eval(f"__set('birthThird', '{third}')")
            s = state()
            base = ref_base(count)
            birth = ref_birth(first, second, third)
            total = base + birth
            tag = f"c{count}/f{int(first)}s{int(second)}t{third}"
            check(tag + "/base", s["base"] == fmt(base), f"{s['base']} != {fmt(base)}")
            check(tag + "/baseDetail", s["baseDetail"] == ref_detail(count), s["baseDetail"])
            check(tag + "/birth", s["birth"] == fmt(birth), f"{s['birth']} != {fmt(birth)}")
            check(tag + "/total", s["total"] == fmt(total), f"{s['total']} != {fmt(total)}")
            check(tag + "/applied", s["applied"] == fmt(total), s["applied"])
            check(tag + "/saving", s["saving"] == fmt(total + int(total * 0.1)), f"{s['saving']} != {fmt(total + int(total * 0.1))}")
            check(tag + "/note", s["note"] == ref_note(count, first, second, third), s["note"])

    # 3) taxBefore cap + comma formatting + invalid input
    scenarios = [
        ("500,000", 2, 0), ("1500000", 2, 0), ("1,050,000", 3, 3), ("0", 1, 0),
        ("275,000", 1, 0), ("abc", 2, 0), ("", 2, 0), (" 700000 ", 3, 1),
    ]
    for tax_str, count, third in scenarios:
        ctx.eval("__reset()")
        ctx.eval(f"__set('eligibleChildren', '{count}')")
        ctx.eval(f"__set('birthThird', '{third}')")
        ctx.eval(f"__type('taxBefore', {json.dumps(tax_str)})")
        s = state()
        total = ref_base(count) + third * 700000
        applied = ref_applied(tax_str, total)
        tag = f"tax[{tax_str}]/c{count}/t{third}"
        check(tag + "/applied", s["applied"] == fmt(applied), f"{s['applied']} != {fmt(applied)}")
        check(tag + "/saving", s["saving"] == fmt(applied + int(applied * 0.1)), s["saving"])
        exp_note = ref_cap_note(tax_str, total)
        if exp_note is not None:
            check(tag + "/capNote", s["capNote"] == exp_note, f"{s['capNote']} != {exp_note}")
        if tax_str.replace(",", "").replace(" ", "").isdigit():
            expected_value = f"{int(tax_str.replace(',', '').replace(' ', '')):,}"
            check(tag + "/comma", s["taxBefore"] == expected_value, f"{s['taxBefore']} != {expected_value}")

    # 4) birthYear all years
    for year in range(2000, 2027):
        ctx.eval(f"__set('birthYear', '{year}')")
        s = state()
        verdict, note, cls = ref_year(year)
        check(f"year{year}/verdict", s["verdict"] == verdict, s["verdict"])
        check(f"year{year}/note", s["yearNote"] == note, s["yearNote"])
        check(f"year{year}/class", s["verdictClass"] == cls, s["verdictClass"])

    # 5) calc button + reset behaviour
    ctx.eval("__reset()")
    ctx.eval("__set('eligibleChildren', '4')")
    ctx.eval("__check('birthSecond', true)")
    ctx.eval("__set('birthYear', '2017')")
    ctx.eval("__calc()")
    s = state()
    check("calc/after4", s["total"] == "1,850,000원", s["total"])
    check("calc/year2017", s["verdict"] == "대상 아님", s["verdict"])
    ctx.eval("__reset()")
    s = state()
    check("reset/total", s["total"] == "550,000원", s["total"])
    check("reset/values", s["eligibleChildren"] == "2" and s["birthThird"] == "0" and s["taxBefore"] == ""
          and s["birthYear"] == "2015" and s["birthFirst"] is False and s["birthSecond"] is False, s)
    check("reset/verdict", s["verdict"] == "대상", s["verdict"])

    # 6) hand-calculated sanity cases
    ctx.eval("__reset()")
    ctx.eval("__check('birthSecond', true)")
    s = state()
    check("hand/1+second", s["total"] == "1,050,000원" and s["saving"] == "1,155,000원", s["total"])
    ctx.eval("__reset()")
    ctx.eval("__set('eligibleChildren', '3')")
    ctx.eval("__check('birthFirst', true)")
    ctx.eval("__check('birthSecond', true)")
    ctx.eval("__set('birthThird', '1')")
    s = state()
    check("hand/3+twins", s["total"] == "2,450,000원", s["total"])
    check("hand/3+twins/note", s["note"] == "자녀 3명 기준 · 출산·입양 공제(첫째 30만원, 둘째 50만원, 셋째 이상 1명)", s["note"])

    print(f"\npassed {passed}, failed {len(failures)}")
    for f in failures[:60]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
