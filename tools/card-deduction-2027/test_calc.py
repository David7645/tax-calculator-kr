#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/card-deduction-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 신용카드 등 소득공제 계산을 검증한다 (2026-12-27).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 조세특례제한법 제126조의2(2026년 귀속, 2025.12.23. 개정 반영:
① 신용 15%·직불등 30%·전통시장 40%·대중교통 40%·문화체육 30%(총급여 7천만원 이하),
② 최저사용금액 = 총급여 25% (신용→직불→40% 순 차감, 제2항 제6호 가~다),
③ 기본한도: 7천만원 이하 300/350/400만원, 초과 250/275/300만원 (제10항),
④ 추가공제: 한도초과액과 전통시장·대중교통(+7천만원 이하 문화체육) 공제액 합계 중 작은 금액,
   한도는 7천만원 이하 300만원·초과 200만원 (제11항),
⑤ 절세 효과 6.6%·16.5%·26.4%·38.5%)로 독립 계산해 대조한다.
"""
import json
import math
import random
import re
import sys
from fractions import Fraction

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/card-deduction-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["salary", "children", "card", "debit", "market", "transit", "culture",
       "ex1Btn", "ex2Btn", "calcBtn", "resetBtn",
       "resWarn", "resStatus", "resMin", "resTotalUse", "resGross", "resLimit", "resLimitNote",
       "resAdd", "resAddNote", "resDeduction", "resCultureNote", "resNote",
       "save6", "save15", "save24", "save35"]

DEFAULTS = {"salary": "50,000,000", "children": "2", "card": "11,000,000", "debit": "6,000,000",
            "market": "0", "transit": "1,000,000", "culture": "0"}

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', textContent:'', className:'', handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__DEFAULTS_JS__
Number.prototype.toLocaleString = function(){
  var n = Number(this);
  var neg = n < 0; if (neg) n = -n;
  var s = String(Math.round(n));
  var parts = s.split('.');
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + parts.join('.');
};
var document = {
  getElementById: function(id){ return __els[id] || null; },
  addEventListener: function(){}
};
var window = {};
"""

BOOT = r"""
function __setRaw(id, val){ __els[id].value = String(val); }
function __fire(id, ev){
  var e = __els[id];
  var h = e.handlers[ev];
  if (h) h.call(e, {});
}
function __setNum(id, val){
  __els[id].value = String(val);
  __fire(id, 'input');
}
function __setSel(id, val){ __els[id].value = String(val); __fire(id, 'change'); }
function __fillAll(o){
  __els.children.value = String(o.children);
  __els.salary.value = o.salary;
  __els.card.value = o.card;
  __els.debit.value = o.debit;
  __els.market.value = o.market;
  __els.transit.value = o.transit;
  __els.culture.value = o.culture;
  __fire('calcBtn', 'click');
}
function __state(){
  var ids = ["resWarn","resStatus","resMin","resTotalUse","resGross","resLimit","resLimitNote",
             "resAdd","resAddNote","resDeduction","resCultureNote","resNote",
             "save6","save15","save24","save35"];
  var o = {};
  for (var i=0;i<ids.length;i++){ o[ids[i]] = __els[ids[i]].textContent; }
  return JSON.stringify(o);
}
function __rawVals(){ return JSON.stringify({salary:__els.salary.value, children:__els.children.value,
  card:__els.card.value, debit:__els.debit.value, market:__els.market.value,
  transit:__els.transit.value, culture:__els.culture.value}); }
"""


def fmt(n):
    return "{:,}".format(int(round(n)))


def fmt_won(n):
    return fmt(n) + "원"


def expected(G, ch, card, debit, market, transit, culture):
    low = G <= 70_000_000
    cul = culture if low else 0
    MIN = (G * 25) // 100
    TOTAL = card + debit + market + transit + cul
    if low:
        B = 3_000_000 if ch == "0" else (3_500_000 if ch == "1" else 4_000_000)
    else:
        B = 2_500_000 if ch == "0" else (2_750_000 if ch == "1" else 3_000_000)
    label = "없음" if ch == "0" else ("1명" if ch == "1" else "2명 이상")
    extra_cap = 3_000_000 if low else 2_000_000
    extra_eligible = 0
    if TOTAL <= MIN:
        pre = add = final = 0
    else:
        gross = Fraction(card * 15 + debit * 30 + market * 40 + transit * 40 + cul * 30, 100)
        if MIN <= card:
            minus = Fraction(MIN * 15, 100)
        elif MIN <= card + debit + cul:
            minus = Fraction(card * 15, 100) + Fraction((MIN - card) * 30, 100)
        else:
            minus = (Fraction(card * 15, 100) + Fraction((debit + cul) * 30, 100)
                     + Fraction((MIN - card - debit - cul) * 40, 100))
        val = gross - minus
        pre = max(0, math.floor(val))
        if pre <= B:
            add = 0
            final = pre
        else:
            extra_eligible = (market * 40 + transit * 40 + (cul * 30 if low else 0)) // 100
            add = min(pre - B, extra_cap, extra_eligible)
            final = B + add
    st = {
        "resMin": fmt_won(MIN),
        "resTotalUse": fmt_won(TOTAL),
        "resLimit": fmt_won(B),
        "resLimitNote": "총급여 " + ("7,000만원 이하" if low else "7,000만원 초과") + " · 자녀등 " + label + " → 기본한도 " + fmt_won(B),
        "resGross": fmt_won(pre),
        "resAdd": fmt_won(add),
        "resDeduction": fmt_won(final),
    }
    if TOTAL <= MIN:
        st["resStatus"] = "사용액 합계가 최저사용금액(" + fmt_won(MIN) + ") 이하라 공제액이 없습니다."
    elif pre <= B:
        st["resStatus"] = "총급여의 25%(" + fmt_won(MIN) + ")를 넘는 사용액에 공제율을 적용했습니다."
    else:
        st["resStatus"] = "기본한도 " + fmt_won(B) + "을 넘어 추가공제를 적용했습니다."
    if pre <= B:
        st["resAddNote"] = "기본한도 이내 — 추가공제 없음"
    else:
        st["resAddNote"] = ("한도 초과 " + fmt_won(pre - B) + " · 추가공제 한도 " + fmt_won(extra_cap)
                            + " · 추가대상 공제액 " + fmt_won(extra_eligible) + " → 추가공제 " + fmt_won(add))
    if (not low) and culture > 0:
        st["resCultureNote"] = "총급여가 7,000만원을 초과해 문화체육사용분 30% 공제는 적용되지 않습니다."
    elif low and culture > 0:
        st["resCultureNote"] = "문화체육사용분은 총급여 7,000만원 이하만 30% 공제 대상입니다."
    else:
        st["resCultureNote"] = ""
    st["resNote"] = ("2026년 귀속 · 총급여 " + fmt_won(G) + " · 자녀등 " + label + " · 최저사용금액 "
                     + fmt_won(MIN) + " · 기본한도 " + fmt_won(B) + " · 최종 소득공제 " + fmt_won(final))
    st["save6"] = fmt_won(math.floor(Fraction(final * 66, 1000)))
    st["save15"] = fmt_won(math.floor(Fraction(final * 165, 1000)))
    st["save24"] = fmt_won(math.floor(Fraction(final * 264, 1000)))
    st["save35"] = fmt_won(math.floor(Fraction(final * 385, 1000)))
    st["resWarn"] = ""
    return st


def main():
    prelude = PRELUDE.replace("__IDS__", json.dumps(IDS)).replace(
        "__DEFAULTS_JS__",
        "\n".join("__els[{0}].value = {1};".format(json.dumps(k), json.dumps(v)) for k, v in DEFAULTS.items()))
    ctx = quickjs.Context()
    ctx.eval("var __ctx = globalThis;")
    # expose helpers through global
    ctx.eval(prelude)
    ctx.eval(code)
    ctx.eval(BOOT)

    def state():
        return json.loads(ctx.eval("__state()"))

    def fill(o):
        ctx.eval("__fillAll({0});".format(json.dumps({
            "children": o["children"], "salary": o["salary"], "card": o["card"], "debit": o["debit"],
            "market": o["market"], "transit": o["transit"], "culture": o["culture"]})))

    passed = 0
    failed = 0
    failures = []

    def check(name, o, exp=None):
        nonlocal passed, failed
        fill(o)
        got = state()
        if exp is None:
            exp = expected(o["G"], o["children"], o["card_i"], o["debit_i"], o["market_i"], o["transit_i"], o["culture_i"])
        diffs = {k: (got.get(k), v) for k, v in exp.items() if got.get(k) != v}
        if diffs:
            failed += 1
            if len(failures) < 25:
                failures.append((name, o, diffs))
        else:
            passed += 1

    def mk(G, ch, card, debit, market, transit, culture):
        return {"G": G, "salary": fmt(G), "children": ch, "card": fmt(card), "debit": fmt(debit), "market": fmt(market),
                "transit": fmt(transit), "culture": fmt(culture),
                "card_i": card, "debit_i": debit, "market_i": market, "transit_i": transit, "culture_i": culture}

    # 1) 초기 로드 상태(HTML 값 그대로)
    init = state()
    exp_init = expected(50_000_000, "2", 11_000_000, 6_000_000, 0, 1_000_000, 0)
    if init != exp_init:
        failed += 1
        failures.append(("initial", init, {k: (init.get(k), v) for k, v in exp_init.items() if init.get(k) != v}))
    else:
        passed += 1

    # 2) 계산 예시 1·2 (예시 버튼)
    ctx.eval("__fire('ex1Btn','click');")
    ex1 = state()
    if ex1["resDeduction"] != "1,750,000원" or ex1["resGross"] != "1,750,000원":
        failed += 1
        failures.append(("ex1Btn", ex1, {"resDeduction": (ex1["resDeduction"], "1,750,000원")}))
    else:
        passed += 1
    ctx.eval("__fire('ex2Btn','click');")
    ex2 = state()
    if ex2["resDeduction"] != "5,180,000원" or ex2["resGross"] != "5,475,000원" or ex2["resAdd"] != "1,680,000원":
        failed += 1
        failures.append(("ex2Btn", ex2, {"resDeduction": (ex2["resDeduction"], "5,180,000원")}))
    else:
        passed += 1

    # 3) 초기화 버튼
    ctx.eval("__fire('resetBtn','click');")
    rs = state()
    if rs != exp_init:
        failed += 1
        failures.append(("resetBtn", rs, {}))
    else:
        passed += 1

    # 4) 잘못된 입력
    for bad in [("0", "2", "1,000,000", "0", "0", "0", "0"), ("-5", "2", "1,000,000", "0", "0", "0", "0"),
                ("abc", "2", "1,000,000", "0", "0", "0", "0"), ("", "2", "1,000,000", "0", "0", "0", "0")]:
        fill({"children": bad[1], "salary": bad[0], "card": bad[2], "debit": bad[3], "market": bad[4],
              "transit": bad[5], "culture": bad[6]})
        got = state()
        ok = (got["resWarn"] == "총급여를 0보다 큰 숫자로 입력해 주세요.(예: 50,000,000)"
              and got["resDeduction"] == "—" and got["resNote"] == "" and got["resMin"] == "—")
        if ok:
            passed += 1
        else:
            failed += 1
            failures.append(("bad-salary:" + bad[0], got, {}))
    for col in ["card", "debit", "market", "transit", "culture"]:
        o = {"children": "2", "salary": "50,000,000", "card": "1,000,000", "debit": "1,000,000",
             "market": "1,000,000", "transit": "1,000,000", "culture": "1,000,000"}
        o[col] = "abc"
        fill(o)
        got = state()
        if got["resWarn"] == "사용액은 0 이상의 숫자로 입력해 주세요." and got["resDeduction"] == "—":
            passed += 1
        else:
            failed += 1
            failures.append(("bad-" + col, got, {}))

    # 5) 경계값 손계산 케이스
    edge_cases = [
        # (G, ch, card, debit, market, transit, culture)
        (50_000_000, "0", 12_500_000, 0, 0, 0, 0),          # TOTAL == MIN → 0
        (50_000_000, "0", 12_500_001, 0, 0, 0, 0),          # 1원 초과 → 0.15원 floor 0
        (50_000_000, "0", 13_000_000, 0, 0, 0, 0),          # (13.0-12.5)*15% = 75,000
        (70_000_000, "1", 28_800_000, 7_000_000, 3_000_000, 1_200_000, 0),  # 예시 2
        (70_000_001, "1", 28_800_000, 7_000_000, 3_000_000, 1_200_000, 0),  # 7천만 초과 경계
        (70_000_000, "0", 20_000_000, 0, 0, 0, 0),          # 7천만 이하, 300만 한도: (20-17.5)*15%=375,000
        (70_000_000, "0", 60_000_000, 0, 0, 0, 0),          # 한도 300만: (60-17.5)*15%=637.5만 → 300만
        (70_000_000, "0", 0, 0, 0, 30_000_000, 0),          # 대중교통만: 1200만 - 17.5*40%=700만 → 500만? 30,000,000*.4=12,000,000; minus 17,500,000*.4=7,000,000 => 5,000,000 > 300만 + 추가(대중교통 1200만, cap 300만) → 600만
        (70_000_000, "2", 0, 0, 0, 0, 25_000_000),          # 문화체육만: 7,500,000; minus 17,500,000*30%=5,250,000 => 2,250,000 ≤ 400만
        (70_000_001, "2", 0, 0, 0, 0, 25_000_000),          # 7천만 초과 → 문화체육 제외 → TOTAL 0 → 0
        (100_000_000, "0", 30_000_000, 0, 0, 0, 0),         # 초과: MIN 25,000,000, (30-25)*15%=750,000 ≤ 250만
        (100_000_000, "2", 20_000_000, 0, 5_000_000, 2_000_000, 3_000_000),  # 초과 + 문화체육 제외
        (100_000_000, "2", 0, 0, 5_000_000, 10_000_000, 0), # MIN 25,000,000: 대중·전통 40% ...
        (100_000_000, "0", 10_000_000, 5_000_000, 0, 0, 5_000_000),  # 초과, 문화체육 무시
        (0 + 12_000_000, "1", 0, 0, 0, 12_000_000, 0),      # G=1,200만 → MIN 300만 (대중교통 1,200만*40%=480만 - 300만*40%=120만 = 360만; B 350만 → 초과 10만; 추가대상 480만 cap 300만 → +10만 => 360만)
    ]
    for ec in edge_cases:
        o = mk(*ec)
        check("edge:" + str(ec), o)

    # 6) 무작위 6,000 케이스
    rng = random.Random(20261227)
    for i in range(6000):
        G = rng.choice([
            rng.randint(1, 10) * 1_000_000,
            rng.randint(5_000, 15_000) * 10_000,
            rng.randint(30_000_000, 120_000_000),
            70_000_000, 70_000_001, 69_999_999, 55_000_000, 55_000_001, 88_000_000,
        ])
        ch = rng.choice(["0", "1", "2"])
        card = rng.choice([0, rng.randint(0, 60) * 1_000_000, rng.randint(0, 50_000_000)])
        debit = rng.choice([0, rng.randint(0, 30) * 1_000_000, rng.randint(0, 30_000_000)])
        market = rng.choice([0, rng.randint(0, 10) * 1_000_000, rng.randint(0, 8_000_000)])
        transit = rng.choice([0, rng.randint(0, 3) * 1_000_000, rng.randint(0, 4_000_000)])
        culture = rng.choice([0, rng.randint(0, 5) * 1_000_000, rng.randint(0, 6_000_000)])
        o = mk(G, ch, card, debit, market, transit, culture)
        check("rand:%d" % i, o)

    # 7) 입력 핸들러(콤마 자동 포맷·change) 확인
    ctx.eval("__els.salary.value=''; __els.salary.value='12345678'; __fire('salary','input');")
    rv = json.loads(ctx.eval("__rawVals()"))
    if rv["salary"] == "12,345,678":
        passed += 1
    else:
        failed += 1
        failures.append(("format-salary", rv, {"salary": (rv["salary"], "12,345,678")}))
    ctx.eval("__els.children.value='1'; __fire('children','change');")
    st = state()
    if st["resLimit"] == "3,500,000원" and st["resLimitNote"].find("1명") >= 0:
        passed += 1
    else:
        failed += 1
        failures.append(("children-change", st, {"resLimit": (st["resLimit"], "3,500,000원")}))

    print("PASS", passed, "FAIL", failed)
    for f in failures[:25]:
        print("----")
        print(f[0])
        print(" input:", f[1])
        for k, (g, e) in list(f[2].items())[:8]:
            print("  ", k, "got:", repr(g), "exp:", repr(e))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
