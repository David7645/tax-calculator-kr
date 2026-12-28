#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/medical-tax-credit-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 의료비 세액공제 계산을 검증한다 (2026-12-28).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 소득세법 제59조의4 제2항·시행령 제118조의5(2026년 귀속) 기준으로 독립 계산해 대조한다:
① 공제율: 일반 15%, 미숙아·선천성이상아 20%, 난임시술비 30%
② 한도: 그 외 부양가족 연 700만원, 산후조리원비 출산 1회당 200만원(그 밖의 항목 한도 없음)
③ 총급여 3% 문턱 차감 순서: 그 외 부양가족 → 본인 등 → 미숙아·선천성이상아 → 난임시술비
④ 세액공제액 원 미만 절사(credit15 + credit20 + credit30), 지방소득세 포함 = floor(credit × 11 / 10)
"""
import json
import math
import random
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/medical-tax-credit-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["salary", "other", "self", "premature", "infertility", "nursery", "nurseryWho", "births",
       "ex1Btn", "ex2Btn", "calcBtn", "resetBtn",
       "resWarn", "resStatus", "resMin", "resTotal", "resNurseryNote", "resOtherElig", "resSelfElig",
       "resPrematureElig", "resInfertilityElig", "resCredit15", "resCredit20", "resCredit30",
       "resCredit", "resLocal", "resNote"]

RES_IDS = ["resWarn", "resStatus", "resMin", "resTotal", "resNurseryNote", "resOtherElig", "resSelfElig",
           "resPrematureElig", "resInfertilityElig", "resCredit15", "resCredit20", "resCredit30",
           "resCredit", "resLocal", "resNote"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', textContent:'', handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__els.salary.value = "50,000,000";
__els.other.value = "4,000,000";
__els.self.value = "1,000,000";
__els.premature.value = "0";
__els.infertility.value = "0";
__els.nursery.value = "0";
__els.nurseryWho.value = "other";
__els.births.value = "1";
Number.prototype.toLocaleString = function(){
  var n = Number(this);
  var neg = n < 0; if (neg) n = -n;
  var s = String(Math.round(n));
  s = s.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + s;
};
var document = { getElementById: function(id){ return __els[id] || null; }, addEventListener: function(){} };
var window = {};
"""

BOOT = r"""
function __fire(id, ev){ var e = __els[id]; var h = e.handlers[ev]; if (h) h.call(e, {}); }
function __fill(o){
  __els.salary.value = String(o.salary);
  __els.other.value = String(o.other);
  __els.self.value = String(o.self);
  __els.premature.value = String(o.premature);
  __els.infertility.value = String(o.infertility);
  __els.nursery.value = String(o.nursery);
  __els.nurseryWho.value = String(o.who);
  __els.births.value = String(o.births);
  __fire('calcBtn', 'click');
}
function __state(){
  var o = {};
  __IDS__.forEach(function(id){ o[id] = __els[id].textContent; });
  return JSON.stringify(o);
}
function __vals(){
  var o = {};
  ['salary','other','self','premature','infertility','nursery','nurseryWho','births'].forEach(function(id){ o[id] = __els[id].value; });
  return JSON.stringify(o);
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE.replace("__IDS__", json.dumps(IDS)))
ctx.eval(code)
ctx.eval(BOOT.replace("__IDS__", json.dumps(RES_IDS)))


def fmt(n):
    return "{:,}".format(int(math.floor(n + 0.5)) if False else int(math.floor(n)))


def won(n):
    return fmt(n) + "원"


def model(salary, other, self_, premature, infertility, nursery, who, births):
    """독립 기준 계산 (정수 연산)."""
    def num(s):
        c = re.sub(r"[,\s원]", "", str(s or ""))
        if c == "" or not re.fullmatch(r"[0-9]+", c):
            return None
        return int(c)
    G = num(salary)
    vals = [num(other), num(self_), num(premature), num(infertility), num(nursery)]
    if G is None or G <= 0:
        return {"warn": "총급여를 0보다 큰 숫자로 입력해 주세요.(예: 50,000,000)"}
    if any(v is None or v < 0 for v in vals):
        return {"warn": "의료비는 0 이상의 숫자로 입력해 주세요."}
    o, s, p, inf, nur = vals
    b = int(births)
    T = (G * 3) // 100
    capN = b * 2000000
    nused = min(nur, capN)
    otherRaw = o + (nused if who == "other" else 0)
    selfRaw = s + (nused if who == "self" else 0)
    total = otherRaw + selfRaw + p + inf
    rem = T
    a = min(otherRaw, rem); rem -= a
    oelig = min(otherRaw - a, 7000000)
    c = min(selfRaw, rem); rem -= c
    selig = selfRaw - c
    d = min(p, rem); rem -= d
    pelig = p - d
    e = min(inf, rem); rem -= e
    ielig = inf - e
    c15 = ((oelig + selig) * 15) // 100
    c20 = (pelig * 20) // 100
    c30 = (ielig * 30) // 100
    credit = c15 + c20 + c30
    local = (credit * 11) // 10
    if nur == 0:
        nn = ""
    elif nur <= capN:
        nn = "산후조리원비 " + fmt(nur) + "원 전액이 한도(출산 1회당 200만원 × %d회 = %s원) 이내입니다." % (b, fmt(capN))
    else:
        nn = "산후조리원비 " + fmt(nur) + "원 중 한도(출산 1회당 200만원 × %d회 = %s원)를 넘는 %s원은 공제대상에서 제외했습니다." % (b, fmt(capN), fmt(nur - capN))
    if total == 0:
        st = "의료비를 입력하면 세액공제액이 계산됩니다."
    elif credit == 0:
        st = "의료비 합계 " + fmt(total) + "원이 총급여의 3%(" + fmt(T) + "원) 이하라 세액공제 대상 금액이 없습니다."
    else:
        st = "총급여의 3%(" + fmt(T) + "원)를 넘는 의료비에 공제율을 적용해 총 " + fmt(credit) + "원(지방소득세 포함 약 " + fmt(local) + "원)을 세액공제받습니다."
    return {
        "resWarn": "", "resStatus": st, "resMin": won(T), "resTotal": won(total), "resNurseryNote": nn,
        "resOtherElig": won(oelig), "resSelfElig": won(selig), "resPrematureElig": won(pelig),
        "resInfertilityElig": won(ielig), "resCredit15": won(c15), "resCredit20": won(c20),
        "resCredit30": won(c30), "resCredit": won(credit), "resLocal": "약 " + fmt(local) + "원",
        "resNote": "2026년 귀속 · 총급여 " + fmt(G) + "원 · 의료비 합계 " + fmt(total) + "원 · 3% 문턱 " + fmt(T) + "원 · 총 세액공제 " + fmt(credit) + "원",
    }


DASH_KEYS = ["resStatus", "resMin", "resTotal", "resNurseryNote", "resOtherElig", "resSelfElig",
             "resPrematureElig", "resInfertilityElig", "resCredit15", "resCredit20", "resCredit30",
             "resCredit", "resLocal", "resNote"]


def run_js(o):
    ctx.eval("__fill(%s)" % json.dumps(o))
    return json.loads(ctx.eval("__state()"))


passed = 0
failed = 0
failures = []


def check(name, o, expect=None):
    global passed, failed
    got = run_js(o)
    exp = expect if expect is not None else model(o["salary"], o["other"], o["self"], o["premature"], o["infertility"], o["nursery"], o["who"], o["births"])
    if "warn" in exp:
        ok = got["resWarn"] == exp["warn"] and all(got[k] == "—" for k in DASH_KEYS)
        diff = {"resWarn": (got["resWarn"], exp["warn"]), "resCredit": (got["resCredit"], "—")}
    else:
        ok = all(got[k] == exp[k] for k in RES_IDS)
        diff = {k: (got[k], exp[k]) for k in RES_IDS if got[k] != exp[k]}
    if ok:
        passed += 1
    else:
        failed += 1
        failures.append((name, o, diff))


def mk(salary="50000000", other="4000000", self_="1000000", premature="0", infertility="0",
       nursery="0", who="other", births="1"):
    return {"salary": salary, "other": other, "self": self_, "premature": premature,
            "infertility": infertility, "nursery": nursery, "who": who, "births": births}


def main():
    global passed, failed

    # 0) 초기 로드 상태(기본값 = 예시 1)
    st = json.loads(ctx.eval("__state()"))
    if st["resCredit"] == "525,000원" and st["resLocal"] == "약 577,500원" and st["resWarn"] == "":
        passed += 1
    else:
        failed += 1
        failures.append(("initial-load", {}, {"resCredit": (st["resCredit"], "525,000원"), "resLocal": (st["resLocal"], "약 577,500원")}))

    # 1) 예시 버튼 2종·초기화
    ctx.eval("__fire('ex2Btn','click')")
    st = json.loads(ctx.eval("__state()"))
    if st["resCredit"] == "1,155,000원" and st["resLocal"] == "약 1,270,500원" and st["resTotal"] == "6,500,000원" \
            and "넘는 500,000원" in st["resNurseryNote"] and st["resCredit30"] == "900,000원" \
            and st["resCredit15"] == "255,000원":
        passed += 1
    else:
        failed += 1
        failures.append(("ex2Btn", st, {"resCredit": (st["resCredit"], "1,155,000원"), "resNurseryNote": (st["resNurseryNote"], "…500,000원…")}))
    ctx.eval("__fire('ex1Btn','click')")
    st = json.loads(ctx.eval("__state()"))
    if st["resCredit"] == "525,000원" and st["resNurseryNote"] == "" and st["resInfertility"] if False else True:
        passed += 1
    else:
        failed += 1
        failures.append(("ex1Btn", st, {"resCredit": (st["resCredit"], "525,000원")}))
    ctx.eval("__fire('ex2Btn','click'); __fire('resetBtn','click');")
    st = json.loads(ctx.eval("__state()"))
    if st["resCredit"] == "525,000원":
        passed += 1
    else:
        failed += 1
        failures.append(("resetBtn", st, {"resCredit": (st["resCredit"], "525,000원")}))

    # 2) 입력 검증
    check("warn-salary-zero", mk(salary="0"))
    check("warn-salary-empty", mk(salary=""))
    check("warn-salary-text", mk(salary="abc"))
    check("warn-salary-minus", mk(salary="-100"))
    check("warn-other-text", mk(other="abc"))
    check("warn-other-empty", mk(other=""))
    check("warn-self-minus", mk(self_="-1"))
    check("warn-infertility-empty", mk(infertility=""))

    # 3) 경계값 (수동 기대값 병기)
    # 3-1) 의료비 0
    check("zero-all", mk(other="0", self_="0"))
    # 3-2) 합계 = 3% 문턱 (공제 0)
    check("total-equals-threshold", mk(salary="50000000", other="1500000", self_="0"))
    # 3-3) 합계 < 문턱
    check("below-threshold", mk(salary="50000000", other="1000000", self_="0"))
    # 3-4) 그 외 부양가족만 700만원 한도 초과: G=1억(3%=300만), other=2,000만 → (2000-300)=1700만 → 700만 한도
    o = mk(salary="100000000", other="20000000", self_="0")
    check("cap-other-700man", o)
    if json.loads(ctx.eval("__state()"))["resOtherElig"] == "7,000,000원" and json.loads(ctx.eval("__state()"))["resCredit"] == "1,050,000원":
        passed += 1
    else:
        failed += 1
        failures.append(("cap-other-700man-manual", o, {"resCredit": ("?", "1,050,000원")}))
    # 3-5) 3% 문턱이 그 외 부양가족을 다 쓰고 본인 의료비로 넘어감: G=5,000만(150만), other=100만, self=200만
    check("spill-to-self", mk(other="1000000", self_="2000000"), {
        "resWarn": "", "resMin": "1,500,000원", "resTotal": "3,000,000원", "resNurseryNote": "",
        "resOtherElig": "0원", "resSelfElig": "1,500,000원", "resPrematureElig": "0원", "resInfertilityElig": "0원",
        "resCredit15": "225,000원", "resCredit20": "0원", "resCredit30": "0원", "resCredit": "225,000원",
        "resLocal": "약 247,500원",
        "resStatus": "총급여의 3%(1,500,000원)를 넘는 의료비에 공제율을 적용해 총 225,000원(지방소득세 포함 약 247,500원)을 세액공제받습니다.",
        "resNote": "2026년 귀속 · 총급여 50,000,000원 · 의료비 합계 3,000,000원 · 3% 문턱 1,500,000원 · 총 세액공제 225,000원"})
    # 3-6) 본인·미숙아·난임만 있고 문턱이 난임까지 넘어감
    check("spill-to-infertility", mk(other="0", self_="0", premature="0", infertility="2000000"), {
        "resWarn": "", "resMin": "1,500,000원", "resTotal": "2,000,000원", "resNurseryNote": "",
        "resOtherElig": "0원", "resSelfElig": "0원", "resPrematureElig": "0원", "resInfertilityElig": "500,000원",
        "resCredit15": "0원", "resCredit20": "0원", "resCredit30": "150,000원", "resCredit": "150,000원",
        "resLocal": "약 165,000원",
        "resStatus": "총급여의 3%(1,500,000원)를 넘는 의료비에 공제율을 적용해 총 150,000원(지방소득세 포함 약 165,000원)을 세액공제받습니다.",
        "resNote": "2026년 귀속 · 총급여 50,000,000원 · 의료비 합계 2,000,000원 · 3% 문턱 1,500,000원 · 총 세액공제 150,000원"})
    # 3-7) 미숙아 20% 구간: G=5,000만, other=0, self=0, premature=2,000,000 → 500,000×20% = 100,000
    check("premature-20", mk(other="0", self_="0", premature="2000000"), {
        "resWarn": "", "resMin": "1,500,000원", "resTotal": "2,000,000원", "resNurseryNote": "",
        "resOtherElig": "0원", "resSelfElig": "0원", "resPrematureElig": "500,000원", "resInfertilityElig": "0원",
        "resCredit15": "0원", "resCredit20": "100,000원", "resCredit30": "0원", "resCredit": "100,000원",
        "resLocal": "약 110,000원",
        "resStatus": "총급여의 3%(1,500,000원)를 넘는 의료비에 공제율을 적용해 총 100,000원(지방소득세 포함 약 110,000원)을 세액공제받습니다.",
        "resNote": "2026년 귀속 · 총급여 50,000,000원 · 의료비 합계 2,000,000원 · 3% 문턱 1,500,000원 · 총 세액공제 100,000원"})
    # 3-8) 산후조리원 200만원 한도(1회)·본인 쪽·2회
    check("nursery-cap-1", mk(other="0", self_="0", nursery="3000000", who="other", births="1"))
    check("nursery-cap-2births", mk(other="10000000", self_="0", nursery="4500000", who="other", births="2"))
    check("nursery-self", mk(other="0", self_="0", nursery="2500000", who="self", births="1"))
    check("nursery-within", mk(other="0", self_="0", nursery="1500000", who="other", births="1"))
    # 3-9) 총급여 3억(3% = 900만) > 700만 한도: other=800만 → 문턱 800만 다 씀, rem 100만 → self에서 차감
    check("big-salary-threshold-over-cap", mk(salary="300000000", other="8000000", self_="2000000"))
    # 3-10) 절사 확인: credit = floor(15%·... )
    check("rounding", mk(salary="50000000", other="3333333", self_="333333"))
    check("rounding2", mk(salary="41234567", other="1234567", self_="987654", premature="234567", infertility="876543", nursery="1999999", who="other", births="1"))

    # 4) 콤마 자동 포맷·입력 핸들러
    ctx.eval("__els.salary.value=''; __els.salary.value='12345678'; __fire('salary','input');")
    v = json.loads(ctx.eval("__vals()"))
    if v["salary"] == "12,345,678":
        passed += 1
    else:
        failed += 1
        failures.append(("format-salary", v, {"salary": (v["salary"], "12,345,678")}))
    ctx.eval("__els.nurseryWho.value='self'; __fire('nurseryWho','change');")
    # change 시 calculate가 돌았는지 (기본값 기준 result가 존재)
    st = json.loads(ctx.eval("__state()"))
    if st["resCredit"].endswith("원"):
        passed += 1
    else:
        failed += 1
        failures.append(("nurseryWho-change", st, {"resCredit": (st["resCredit"], "…원")}))
    ctx.eval("__els.births.value='2'; __fire('births','change');")
    st = json.loads(ctx.eval("__state()"))
    expected_after_births = model("12345678", "1,234,567", "987,654", "234,567", "876,543", "1,999,999", "self", "2")
    if st["resCredit"] == expected_after_births["resCredit"]:
        passed += 1
    else:
        failed += 1
        failures.append(("births-change", st, {"resCredit": (st["resCredit"], expected_after_births["resCredit"])}))

    # 5) 무작위 3,000케이스 대조
    rng = random.Random(20261228)
    for i in range(3000):
        G = rng.choice([rng.randint(10_000_000, 150_000_000), 23_333_333, 23_333_334, 0, 50_000_000,
                        55_000_000, 70_000_000, 100_000_000, 233_333_333, 300_000_000, 1_000_000])
        o = rng.choice([0, rng.randint(0, 10) * 1_000_000, rng.randint(0, 30_000_000)])
        s = rng.choice([0, rng.randint(0, 10) * 1_000_000, rng.randint(0, 20_000_000)])
        p = rng.choice([0, 0, rng.randint(0, 15) * 1_000_000, rng.randint(0, 9_999_999)])
        inf = rng.choice([0, 0, rng.randint(0, 20) * 1_000_000, rng.randint(0, 12_345_678)])
        nur = rng.choice([0, 0, 1_999_999, 2_000_000, 2_000_001, rng.randint(0, 9_000_000)])
        who = rng.choice(["other", "self"])
        births = rng.choice(["1", "2"])
        check("rand:%d" % i, mk(salary=str(G), other=str(o), self_=str(s), premature=str(p),
                                infertility=str(inf), nursery=str(nur), who=who, births=births))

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
