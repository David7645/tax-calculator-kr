#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/parental-leave-pay/index.html 의 인라인 JS 를 quickjs 로 실행해 육아휴직 급여 계산을 검증한다 (2026-12-22).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 같은 산식(고용보험법 시행령 제95조·제95조의3: 1~3개월 250만, 4~6개월 200만,
7개월~ 통상임금 80%·160만, 하한 70만 / 6+6 250·250·300·350·400·450만 / 한부모 300·200·160만)으로
독립 계산해 대조한다.
"""
import json
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/parental-leave-pay/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["monthlyWage", "leaveMonths", "caseType", "bothWrap", "bothMonths", "wageChips",
       "resTotal", "resTotalNote", "resTable", "resCaseNote",
       "momWage", "dadWage", "familyMonths", "resMomTotal", "resDadTotal", "resFamilyTotal", "resFamilyNote",
       "calcBtn", "resetBtn"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
  style:{ display:'' }, handlers:{}, _cls:{},
  classList:{ add:function(c){ this._o._cls[c]=true; }, remove:function(c){ delete this._o._cls[c]; },
              contains:function(c){ return !!this._o._cls[c]; } },
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); __els[id].classList._o = __els[id]; });
Number.prototype.toLocaleString = function(){
  var n = Number(this);
  var neg = n < 0; if (neg) n = -n;
  var s = String(n);
  var parts = s.split('.');
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + parts.join('.');
};
var document = { getElementById: function(id){ return __els[id] || null; }, addEventListener: function(){} };
var window = {};
""".replace("__IDS__", json.dumps(IDS))

BOOT = r"""
__els.monthlyWage.value = '3,000,000';
__els.leaveMonths.value = '12';
__els.caseType.value = 'normal';
__els.bothWrap.style.display = 'none';
__els.bothMonths.value = '6';
__els.momWage.value = '3,000,000';
__els.dadWage.value = '3,000,000';
__els.familyMonths.value = '6';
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
function __chip(val){
  var el = __els.wageChips;
  el.handlers['click'].call(el, { target: { closest: function(){ return { getAttribute: function(){ return String(val); } }; } } });
}
function __rows(){
  var h = __els.resTable.innerHTML;
  var out = [];
  var re = /<tr><td>(\d+)개월차<\/td><td>(\d+)%<\/td><td>([^<]*)<\/td><td>([^<]*)<\/td><\/tr>/g;
  var m;
  while ((m = re.exec(h)) !== null) out.push([m[1], m[2], m[3], m[4]]);
  return out;
}
function __state(){
  return JSON.stringify({
    total: __els.resTotal.textContent, note: __els.resTotalNote.textContent,
    caseNote: __els.resCaseNote.textContent, rows: __rows(),
    mom: __els.resMomTotal.textContent, dad: __els.resDadTotal.textContent,
    family: __els.resFamilyTotal.textContent, familyNote: __els.resFamilyNote.textContent,
    bothDisplay: __els.bothWrap.style.display,
    wage: __els.monthlyWage.value, caseType: __els.caseType.value,
    leaveMonths: __els.leaveMonths.value, bothMonths: __els.bothMonths.value,
    momWage: __els.momWage.value, dadWage: __els.dadWage.value, familyMonths: __els.familyMonths.value
  });
}
"""

BOTH6_CAPS = [2500000, 2500000, 3000000, 3500000, 4000000, 4500000]
FLOOR = 700000


def fmt(n: int) -> str:
    return f"{int(n):,}원"


def ref_monthly(wage: int, m: int, case_type: str, both_months: int):
    rate = 80 if m >= 7 else 100
    cand = wage if rate == 100 else (wage * 80) // 100
    if case_type == "normal":
        cap = 2500000 if m <= 3 else (2000000 if m <= 6 else 1600000)
    elif case_type == "single":
        cap = 3000000 if m <= 3 else (2000000 if m <= 6 else 1600000)
    else:  # both6
        if m <= 6 and m <= both_months:
            cap = BOTH6_CAPS[m - 1]
        elif m <= 6 and m > both_months:
            cap = 2000000
        else:
            cap = 1600000
    pay = min(cand, cap)
    if pay < FLOOR:
        pay = FLOOR
    return rate, cap, pay


def ref_compute(wage: int, months: int, case_type: str, both_months: int):
    rows = []
    total = 0
    for m in range(1, months + 1):
        rate, cap, pay = ref_monthly(wage, m, case_type, both_months)
        rows.append([str(m), str(rate), fmt(cap), fmt(pay)])
        total += pay
    return rows, total


CASE_LABEL = {"normal": "일반", "both6": "6+6 부모육아휴직제", "single": "한부모"}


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

    # 1) page-load defaults
    s = state()
    rows, total = ref_compute(3000000, 12, "normal", 6)
    check("load/total", s["total"] == fmt(total) == "23,100,000원", s["total"])
    check("load/note", s["note"] == "12개월 기준 · 월 통상임금 3,000,000원 · 일반", s["note"])
    check("load/rows", s["rows"] == rows, f"{s['rows'][:2]} vs {rows[:2]}")
    check("load/caseNote", "고용보험법 시행령 제95조" in s["caseNote"], s["caseNote"])
    check("load/bothHidden", s["bothDisplay"] == "none", s["bothDisplay"])
    rows2, m_tot = ref_compute(3000000, 6, "both6", 6)
    check("load/mom", s["mom"] == fmt(m_tot) == "17,000,000원", s["mom"])
    check("load/dad", s["dad"] == fmt(m_tot), s["dad"])
    check("load/family", s["family"] == fmt(m_tot * 2) == "34,000,000원", s["family"])
    check("load/familyNote", "40,000,000원" in s["familyNote"], s["familyNote"])
    print("default:", s["total"], "|", s["family"], "|", s["familyNote"][:60])

    # 2) card 1 cases: (wage, months, caseType, bothMonths)
    cases = []
    for wage in [500000, 699999, 700000, 800000, 874999, 875000, 1000000, 1500000, 1800000,
                 1999999, 2000000, 2000001, 2500000, 3000000, 3333333, 4500000, 8000000]:
        cases.append((wage, 12, "normal", 6))
    for months in [1, 3, 4, 6, 7, 11, 12, 18]:
        cases.append((3000000, months, "normal", 6))
        cases.append((4500000, months, "single", 6))
        cases.append((4500000, months, "both6", 6))
    for both in [1, 2, 3, 4, 5, 6]:
        for wage in [1800000, 2500000, 3000000, 4500000, 8000000]:
            cases.append((wage, 12, "both6", both))
            cases.append((wage, 6, "both6", both))
    for wage in [1000000, 1800000, 2500000, 3000000, 5000000]:
        cases.append((wage, 12, "single", 6))
        cases.append((wage, 7, "single", 6))

    for wage, months, ct, bm in cases:
        ctx.eval("__reset()")
        ctx.eval(f"__set('caseType', '{ct}')")
        ctx.eval(f"__set('bothMonths', '{bm}')")
        ctx.eval(f"__set('leaveMonths', '{months}')")
        ctx.eval(f"__type('monthlyWage', '{wage}')")
        s = state()
        rows, total = ref_compute(wage, months, ct, bm)
        tag = f"{ct}/w{wage}/m{months}/b{bm}"
        check(tag + "/total", s["total"] == fmt(total), f"{s['total']} != {fmt(total)}")
        check(tag + "/rows", s["rows"] == rows, f"rows differ")
        check(tag + "/note", s["note"] == f"{months}개월 기준 · 월 통상임금 {fmt(wage)} · {CASE_LABEL[ct]}", s["note"])
        check(tag + "/display", s["bothDisplay"] == ("" if ct == "both6" else "none"), s["bothDisplay"])
        if ct == "both6":
            check(tag + "/caseNote", f"부모가 각각 {bm}개월" in s["caseNote"], s["caseNote"][:60])
        elif ct == "single":
            check(tag + "/caseNote", "한부모 근로자는" in s["caseNote"], s["caseNote"][:60])
        else:
            check(tag + "/caseNote", "일반 육아휴직 급여는" in s["caseNote"], s["caseNote"][:60])

    # 3) boundary sanity checks (hand-calculated)
    ctx.eval("__reset()")
    s = state()
    check("hand/default", s["rows"][0] == ["1", "100", "2,500,000원", "2,500,000원"], s["rows"][0])
    check("hand/m4", s["rows"][3] == ["4", "100", "2,000,000원", "2,000,000원"], s["rows"][3])
    check("hand/m7", s["rows"][6] == ["7", "80", "1,600,000원", "1,600,000원"], s["rows"][6])
    ctx.eval("__type('monthlyWage', '1800000')")
    s = state()
    check("hand/w180m7", s["rows"][6] == ["7", "80", "1,600,000원", "1,440,000원"], s["rows"][6])
    ctx.eval("__type('monthlyWage', '600000')")
    s = state()
    check("hand/floor", all(r[3] == "700,000원" for r in s["rows"]), s["rows"][:2])
    ctx.eval("__reset()")
    ctx.eval("__set('caseType', 'single')")
    ctx.eval("__type('monthlyWage', '4500000')")
    s = state()
    check("hand/single1", s["rows"][0] == ["1", "100", "3,000,000원", "3,000,000원"], s["rows"][0])
    check("hand/single4", s["rows"][3] == ["4", "100", "2,000,000원", "2,000,000원"], s["rows"][3])
    ctx.eval("__reset()")
    ctx.eval("__set('caseType', 'both6')")
    ctx.eval("__type('monthlyWage', '8000000')")
    ctx.eval("__set('leaveMonths', '6')")
    s = state()
    caps = [r[2] for r in s["rows"]]
    check("hand/both6caps", caps == ["2,500,000원", "2,500,000원", "3,000,000원", "3,500,000원", "4,000,000원", "4,500,000원"], str(caps))
    check("hand/both6total", s["total"] == "20,000,000원", s["total"])
    ctx.eval("__set('bothMonths', '3')")
    s = state()
    caps = [r[2] for r in s["rows"]]
    check("hand/both6b3caps", caps == ["2,500,000원", "2,500,000원", "3,000,000원", "2,000,000원", "2,000,000원", "2,000,000원"], str(caps))
    check("hand/both6b3total", s["total"] == "14,000,000원", s["total"])

    # 4) invalid input handling — 빈값·0·비숫자 → NaN → 0원/안내문
    for bad in ["", "0", "abc"]:
        ctx.eval("__reset()")
        ctx.eval(f"__type('monthlyWage', '{bad}')")
        s = state()
        check("bad/" + bad + "/total", s["total"] == "0원", s["total"])
        check("bad/" + bad + "/note", s["note"] == "월 통상임금을 입력해 주세요.", s["note"])
        check("bad/" + bad + "/rows", s["rows"] == [], str(s["rows"]))
    ctx.eval("__reset()")
    ctx.eval("__type('monthlyWage', '')")
    s = state()

    # 5) card 2 cases: (momWage, dadWage, familyMonths)
    fam_cases = [(3000000, 3000000, 6), (4500000, 4500000, 6), (8000000, 8000000, 6),
                 (2000000, 1800000, 6), (3000000, 0, 6), (0, 0, 6), (1000000, 1000000, 1),
                 (1000000, 1000000, 3), (2500000, 4500000, 5), (600000, 600000, 6)]
    for mw, dw, fm in fam_cases:
        ctx.eval("__reset()")
        ctx.eval(f"__set('familyMonths', '{fm}')")
        ctx.eval(f"__type('momWage', '{mw}')")
        ctx.eval(f"__type('dadWage', '{dw}')")
        s = state()
        if mw <= 0 or dw <= 0:
            check(f"fam/w{mw},{dw}/zero", s["mom"] == "0원" and s["dad"] == "0원" and s["family"] == "0원" and s["familyNote"] == "월 통상임금을 입력해 주세요.", s["family"])
            continue
        _, m_tot = ref_compute(mw, fm, "both6", fm)
        _, d_tot = ref_compute(dw, fm, "both6", fm)
        caps_sum = sum(BOTH6_CAPS[:fm])
        check(f"fam/w{mw},{dw},m{fm}/mom", s["mom"] == fmt(m_tot), s["mom"])
        check(f"fam/w{mw},{dw},m{fm}/dad", s["dad"] == fmt(d_tot), s["dad"])
        check(f"fam/w{mw},{dw},m{fm}/total", s["family"] == fmt(m_tot + d_tot), s["family"])
        check(f"fam/w{mw},{dw},m{fm}/note", fmt(caps_sum * 2) in s["familyNote"], s["familyNote"])

    # 6) interaction: chip, calc button, reset
    ctx.eval("__reset()")
    ctx.eval("__chip(4500000)")
    s = state()
    check("chip/wage", s["wage"] == "4,500,000", s["wage"])
    check("chip/total", s["total"] == fmt(ref_compute(4500000, 12, "normal", 6)[1]), s["total"])
    ctx.eval("__type('monthlyWage', '2500000')")
    ctx.eval("__set('leaveMonths', '6')")
    s1 = state()
    ctx.eval("__calc()")
    s2 = state()
    check("calcBtn/same", s1["total"] == s2["total"], f"{s1['total']} {s2['total']}")
    ctx.eval("__reset()")
    s = state()
    check("reset/total", s["total"] == "23,100,000원" and s["family"] == "34,000,000원", s["total"])
    check("reset/type", s["caseType"] == "normal" and s["leaveMonths"] == "12" and s["bothMonths"] == "6", s["caseType"])
    check("reset/familyMonths", s["familyMonths"] == "6", s["familyMonths"])

    print(f"\npassed {passed}, failed {len(failures)} (cases {len(cases)})")
    for f in failures[:40]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
