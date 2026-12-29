#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/car-tax-prepay-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 2027년 자동차세 연납 계산을 검증한다 (2026-12-29).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(click/change/input)를 호출한다.
기대값은 파이썬에서 지방세법 제127조·제128조·제151조, 시행령 제122조·제123조·제125조 기준으로 독립 계산해 대조한다:
① 표준세율(비영업용 승용): 1,000cc 이하 80원/cc, 1,600cc 이하 140원/cc, 1,600cc 초과 200원/cc (전체 배기량에 곱함)
② 그 밖의 승용자동차(전기·태양열·알코올 등): 연 10만원 정액, 차령 경감 없음
③ 차령 경감: 차령 n>=3이면 각 기분세액 = A/2 − (A/2 × 5/100)(n − 2), n은 12로 상한. 기분세액 = floor10(A/2 × (1 − 경감률))
④ 지방교육세 = floor10(납부할 자동차세액 × 30%)
⑤ 연납 공제(이자율 5%): 1월 연세액×334/365, 3월 연세액×275/365, 6월 제2기분×5%, 9월 제2기분×92/184 — 공제액 10원 미만 절사
"""
import json
import math
import random
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/car-tax-prepay-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["carType", "cc", "age",
       "ex1Btn", "ex2Btn", "ex3Btn", "calcBtn", "resetBtn",
       "resWarn", "resStatus", "resBase", "resRate", "resTaxYear", "resEduYear",
       "resTotalYear", "resInstallment", "resAgeNote", "resSmallNote",
       "resJanCredit", "resJanPay", "resJanSave", "resJanRate",
       "resMarCredit", "resMarPay", "resMarSave", "resMarRate",
       "resJunCredit", "resJunPay", "resJunSave", "resJunRate",
       "resSepCredit", "resSepPay", "resSepSave", "resSepRate",
       "resBest", "resNote"]

RES_IDS = ["resStatus", "resBase", "resRate", "resTaxYear", "resEduYear",
           "resTotalYear", "resInstallment", "resAgeNote", "resSmallNote",
           "resJanCredit", "resJanPay", "resJanSave", "resJanRate",
           "resMarCredit", "resMarPay", "resMarSave", "resMarRate",
           "resJunCredit", "resJunPay", "resJunSave", "resJunRate",
           "resSepCredit", "resSepPay", "resSepSave", "resSepRate",
           "resBest", "resNote"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', textContent:'', disabled:false, handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__els.carType.value = "ice";
__els.cc.value = "1,998";
__els.age.value = "6";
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
__IDS__.forEach(function(id){ if (__els[id].handlers['click']) { /* handler registered */ } });
function __state(){
  var o = {};
  __RES_IDS__.forEach(function(id){ o[id] = __els[id].textContent; });
  o['resWarn'] = __els['resWarn'].textContent;
  return JSON.stringify(o);
}
function __set(o){
  __els.carType.value = String(o.carType);
  __els.cc.value = String(o.cc);
  __els.age.value = String(o.age);
  __fire('calcBtn', 'click');
}
function __vals(){
  return JSON.stringify({carType: __els.carType.value, cc: __els.cc.value, age: __els.age.value});
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE.replace("__IDS__", json.dumps(IDS)))
ctx.eval(code)
ctx.eval(BOOT.replace("__IDS__", json.dumps(IDS)).replace("__RES_IDS__", json.dumps(RES_IDS)))


def fmt(n):
    return "{:,}".format(int(n))


def won(n):
    return fmt(n) + "원"


def floor10(x):
    return int(math.floor(x / 10.0)) * 10


def parse_num(s):
    c = re.sub(r"[,\s원]", "", str(s if s is not None else ""))
    if c == "" or not re.fullmatch(r"[0-9]+", c):
        return None
    return int(c)


def model(carType, cc, age):
    """독립 기준 계산. 정수/분수 연산으로만 계산한다."""
    is_ev = carType == "ev"
    ccv = parse_num(cc)
    agev = parse_num(age)
    if (not is_ev) and (ccv is None or ccv < 50 or ccv > 10000):
        return {"warn": "배기량을 50~10,000cc 사이 숫자로 입력해 주세요."}
    if agev is None or agev < 0:
        return {"warn": "차령은 0 이상의 숫자로 입력해 주세요."}

    if is_ev:
        base = 100000
        n = 0
        k = 0           # 경감률(%)
        installment = 50000
        annual_tax = 100000
    else:
        per = 80 if ccv <= 1000 else (140 if ccv <= 1600 else 200)
        base = ccv * per
        n = min(agev, 12)
        k = min(5 * (n - 2), 50) if n >= 3 else 0
        # installment = floor10(base/2 * (100-k)/100) — 정수 분수로 정확히 계산
        num = base * (100 - k)       # base/2 * (100-k)/100 = base*(100-k)/200
        installment = (num // 200) // 10 * 10
        annual_tax = installment * 2

    edu_install = (installment * 3 // 100) * 10
    installment_total = installment + edu_install
    annual_edu = edu_install * 2
    annual_total = annual_tax + annual_edu

    # 1월: 공제 = floor10(annualTax * 334 / 365 * 0.05) → 분수: annualTax*334*5 / 36500 → 10원 절사
    jan_credit = (annual_tax * 334 * 5) // 365000 * 10
    jan_pay_tax = annual_tax - jan_credit
    jan_edu = (jan_pay_tax * 3 // 100) * 10
    jan_pay = jan_pay_tax + jan_edu
    jan_save = annual_total - jan_pay

    mar_credit = (annual_tax * 275 * 5) // 365000 * 10
    mar_pay_tax = annual_tax - mar_credit
    mar_edu = (mar_pay_tax * 3 // 100) * 10
    mar_pay = mar_pay_tax + mar_edu
    mar_save = annual_total - mar_pay

    jun_credit = (installment * 5) // 1000 * 10
    jun_pay2_tax = installment - jun_credit
    jun_edu2 = (jun_pay2_tax * 3 // 100) * 10
    jun_pay = (installment + edu_install) + (jun_pay2_tax + jun_edu2)
    jun_save = annual_total - jun_pay

    # 9월: 제2기분 × 92/184 × 5% = 제2기분 × 5/200
    sep_credit = (installment * 5) // 2000 * 10
    sep_pay2_tax = installment - sep_credit
    sep_edu2 = (sep_pay2_tax * 3 // 100) * 10
    sep_pay = (installment + edu_install) + (sep_pay2_tax + sep_edu2)
    sep_save = annual_total - sep_pay

    def rate_str(save):
        return "약 " + ("%.2f" % (save * 100.0 / annual_total)) + "%"

    rate_pct = "%d%%" % k
    return {
        "resWarn": "",
        "resStatus": "2027년 1월 연납(1.16~2.1) 시 자동차세 공제 " + fmt(jan_credit) + "원을 포함해 연 " + fmt(jan_pay) +
                     "원을 내면 됩니다. 정기분 합계 " + fmt(annual_total) + "원보다 " + fmt(jan_save) +
                     "원(" + rate_str(jan_save) + ") 적습니다.",
        "resBase": "100,000원 (정액)" if is_ev else won(base),
        "resRate": rate_pct,
        "resTaxYear": won(annual_tax),
        "resEduYear": won(annual_edu),
        "resTotalYear": won(annual_total),
        "resInstallment": won(installment_total),
        "resAgeNote": ("전기·태양열·알코올 등 그 밖의 승용차는 연 10만원 정액이며 차령 경감이 적용되지 않습니다." if is_ev
                       else ("차령 2년 이하 → 경감 없음" if k == 0
                             else "차령 %d년 → 경감률 %s (연 5%% × (%d−2))" % (n, rate_pct, n))),
        "resSmallNote": ("연세액(자동차세)이 10만원 이하이므로 지자체가 6월에 1년치를 한꺼번에 부과할 수 있습니다(지방세법 제128조 제4항). 이 경우 제2기분 세액의 5%를 공제합니다."
                         if annual_tax <= 100000 else ""),
        "resJanCredit": won(jan_credit), "resJanPay": won(jan_pay), "resJanSave": won(jan_save), "resJanRate": rate_str(jan_save),
        "resMarCredit": won(mar_credit), "resMarPay": won(mar_pay), "resMarSave": won(mar_save), "resMarRate": rate_str(mar_save),
        "resJunCredit": won(jun_credit), "resJunPay": won(jun_pay), "resJunSave": won(jun_save), "resJunRate": rate_str(jun_save),
        "resSepCredit": won(sep_credit), "resSepPay": won(sep_pay), "resSepSave": won(sep_save), "resSepRate": rate_str(sep_save),
        "resBest": "가장 유리한 시기: 1월 연납 (1.16~2.1) — " + fmt(jan_save) + "원 절약",
        "resNote": "2027년 비영업용 승용차 · " + ("전기차(정액)" if is_ev else fmt(ccv) + "cc · 차령 " + str(n) + "년") +
                   " · 자동차세 " + fmt(annual_tax) + "원 + 지방교육세 " + fmt(annual_edu) + "원 = " + fmt(annual_total) +
                   "원 · 1월 연납 " + fmt(jan_pay) + "원(" + fmt(jan_save) + "원 절약)",
    }


DASH_KEYS = RES_IDS

passed = 0
failed = 0
failures = []


def run_js(o):
    ctx.eval("__set(%s)" % json.dumps(o))
    return json.loads(ctx.eval("__state()"))


def check(name, o, expect=None):
    global passed, failed
    got = run_js(o)
    exp = expect if expect is not None else model(o["carType"], o["cc"], o["age"])
    if "warn" in exp:
        ok = got["resWarn"] == exp["warn"] and all(got[k] == "—" for k in DASH_KEYS)
        diff = {"resWarn": (got["resWarn"], exp["warn"])}
    else:
        ok = got["resWarn"] == "" and all(got[k] == exp[k] for k in RES_IDS)
        diff = {k: (got[k], exp[k]) for k in RES_IDS if got[k] != exp[k]}
        if got["resWarn"] != "":
            diff["resWarn"] = (got["resWarn"], "")
    if ok:
        passed += 1
    else:
        failed += 1
        if len(failures) < 40:
            failures.append((name, o, diff))
    return got


def main():
    global passed, failed

    # 0) 초기 로드 상태 (기본값 = 예시 1: 1,998cc · 차령 6년)
    st = json.loads(ctx.eval("__state()"))
    exp = model("ice", "1,998", "6")
    if st["resWarn"] == "" and all(st[k] == exp[k] for k in RES_IDS):
        passed += 1
    else:
        failed += 1
        failures.append(("initial-load", {}, {k: (st[k], exp[k]) for k in RES_IDS if st[k] != exp[k]}))

    # 1) 예시 버튼 3종·초기화
    ctx.eval("__fire('ex2Btn','click')")
    st = json.loads(ctx.eval("__state()"))
    exp = model("ev", "0", "1")
    if all(st[k] == exp[k] for k in RES_IDS):
        passed += 1
    else:
        failed += 1
        failures.append(("ex2Btn", {}, {k: (st[k], exp[k]) for k in RES_IDS if st[k] != exp[k]}))
    assert st["resTaxYear"] == "100,000원" and st["resEduYear"] == "30,000원" and st["resTotalYear"] == "130,000원"
    assert st["resJanCredit"] == "4,570원" and st["resJanPay"] == "124,050원" and st["resJanSave"] == "5,950원"

    ctx.eval("__fire('ex3Btn','click')")
    st = json.loads(ctx.eval("__state()"))
    exp = model("ice", "2,000", "1")
    if all(st[k] == exp[k] for k in RES_IDS):
        passed += 1
    else:
        failed += 1
        failures.append(("ex3Btn", {}, {k: (st[k], exp[k]) for k in RES_IDS if st[k] != exp[k]}))
    assert st["resTotalYear"] == "520,000원" and st["resJanPay"] == "496,210원" and st["resJanSave"] == "23,790원"
    assert st["resMarPay"] == "500,420원" and st["resJunPay"] == "507,000원" and st["resSepPay"] == "513,500원"

    ctx.eval("__fire('ex1Btn','click')")
    st = json.loads(ctx.eval("__state()"))
    exp = model("ice", "1,998", "6")
    if all(st[k] == exp[k] for k in RES_IDS):
        passed += 1
    else:
        failed += 1
        failures.append(("ex1Btn", {}, {k: (st[k], exp[k]) for k in RES_IDS if st[k] != exp[k]}))
    assert st["resBase"] == "399,600원" and st["resRate"] == "20%" and st["resTaxYear"] == "319,680원"
    assert st["resEduYear"] == "95,900원" and st["resTotalYear"] == "415,580원" and st["resInstallment"] == "207,790원"
    assert st["resJanCredit"] == "14,620원" and st["resJanPay"] == "396,570원" and st["resJanSave"] == "19,010원"
    assert st["resJanRate"] == "약 4.57%"

    ctx.eval("__fire('ex2Btn','click'); __fire('resetBtn','click');")
    st = json.loads(ctx.eval("__state()"))
    if st == json.loads(json.dumps({**st, **model("ice", "1,998", "6")})) and all(st[k] == model("ice", "1,998", "6")[k] for k in RES_IDS):
        passed += 1
    else:
        failed += 1
        failures.append(("resetBtn", {}, {"resTaxYear": (st["resTaxYear"], "319,680원")}))
    # 버튼 클릭 뒤 입력칸 값이 예시 1 값으로 돌아갔는지
    vals = json.loads(ctx.eval("__vals()"))
    if vals["carType"] == "ice" and vals["cc"] == "1,998" and vals["age"] == "6":
        passed += 1
    else:
        failed += 1
        failures.append(("resetBtn-vals", vals, {"cc": (vals["cc"], "1,998")}))

    # 2) 표 4 (차령 2년 이하, 1월 연납) 기대값 고정
    table4 = [("1000", "1", "104,000원", "99,240원", "4,760원"),
              ("1600", "1", "291,200원", "277,880원", "13,320원"),
              ("2000", "1", "520,000원", "496,210원", "23,790원"),
              ("2500", "1", "650,000원", "620,260원", "29,740원")]
    for cc, age, tot, pay, save in table4:
        g = check("table4-%s" % cc, {"carType": "ice", "cc": cc, "age": age})
        if (g["resTotalYear"], g["resJanPay"], g["resJanSave"]) != (tot, pay, save):
            failed += 1
            failures.append(("table4-expect-%s" % cc, {}, {"got": (g["resTotalYear"], g["resJanPay"], g["resJanSave"])}))

    # 3) 차령 경감 경계 (2,000cc)
    for age, rate, annual in [("0", "0%", "400,000원"), ("1", "0%", "400,000원"), ("2", "0%", "400,000원"),
                              ("3", "5%", "380,000원"), ("4", "10%", "360,000원"), ("5", "15%", "340,000원"),
                              ("6", "20%", "320,000원"), ("7", "25%", "300,000원"), ("8", "30%", "280,000원"),
                              ("9", "35%", "260,000원"), ("10", "40%", "240,000원"), ("11", "45%", "220,000원"),
                              ("12", "50%", "200,000원"), ("13", "50%", "200,000원"), ("20", "50%", "200,000원")]:
        g = check("age-%s" % age, {"carType": "ice", "cc": "2000", "age": age})
        if g["resRate"] != rate or g["resTaxYear"] != annual:
            failed += 1
            failures.append(("age-expect-%s" % age, {}, {"got": (g["resRate"], g["resTaxYear"]), "exp": (rate, annual)}))

    # 4) 배기량 구간 경계
    for cc in ["50", "998", "1000", "1001", "1598", "1600", "1601", "1998", "2000", "3342", "9999", "10000"]:
        check("cc-%s" % cc, {"carType": "ice", "cc": cc, "age": "1"})
    # 전기차는 배기량·차령과 무관
    for cc, age in [("0", "0"), ("9999", "12"), ("abc", "1"), ("0", "20")]:
        check("ev-%s-%s" % (cc, age), {"carType": "ev", "cc": cc, "age": age})
    # 전기차(10만원 이하)는 소액 안내 문구가 나오고, 1,000cc 신차(본세 8만원)도 10만원 이하
    g = check("ev-note", {"carType": "ev", "cc": "0", "age": "1"})
    if "10만원 이하" not in g["resSmallNote"]:
        failed += 1
        failures.append(("ev-smallnote", {}, {"resSmallNote": (g["resSmallNote"], "…10만원 이하…")}))
    g = check("cc1000-note", {"carType": "ice", "cc": "1000", "age": "1"})
    if "10만원 이하" not in g["resSmallNote"]:
        failed += 1
        failures.append(("cc1000-smallnote", {}, {"resSmallNote": (g["resSmallNote"], "…10만원 이하…")}))
    g = check("cc1600-nonote", {"carType": "ice", "cc": "1600", "age": "1"})
    if g["resSmallNote"] != "":
        failed += 1
        failures.append(("cc1600-smallnote", {}, {"resSmallNote": (g["resSmallNote"], "")}))

    # 5) 입력 검증
    for o in [{"carType": "ice", "cc": "49", "age": "1"},
              {"carType": "ice", "cc": "10001", "age": "1"},
              {"carType": "ice", "cc": "abc", "age": "1"},
              {"carType": "ice", "cc": "", "age": "1"},
              {"carType": "ice", "cc": "-100", "age": "1"},
              {"carType": "ice", "cc": "2000", "age": "-1"},
              {"carType": "ice", "cc": "2000", "age": "abc"},
              {"carType": "ice", "cc": "2000", "age": ""}]:
        check("warn-%s-%s" % (o["cc"], o["age"]), o)

    # 6) 콤마·공백·'원' 포함 입력 허용
    check("comma-cc", {"carType": "ice", "cc": "1,998", "age": " 6 "})
    check("won-cc", {"carType": "ice", "cc": "2000원", "age": "1"})

    # 7) 무작위 대조 (3,000회)
    random.seed(20261229)
    for i in range(3000):
        t = "ev" if random.random() < 0.15 else "ice"
        cc = str(random.choice([random.randint(50, 10000), random.choice([998, 999, 1000, 1598, 1599, 1600, 1998, 1999, 2000, 2497, 2999, 3342])]))
        age = str(random.randint(0, 16))
        o = {"carType": t, "cc": cc, "age": age}
        got = run_js(o)
        exp = model(t, cc, age)
        ok = got["resWarn"] == "" and all(got[k] == exp[k] for k in RES_IDS)
        if ok:
            passed += 1
        else:
            failed += 1
            if len(failures) < 40:
                failures.append(("random-%d" % i, o, {k: (got[k], exp[k]) for k in RES_IDS if got[k] != exp[k]}))

    print("passed %d / %d, failed %d" % (passed, passed + failed, failed))
    for f in failures[:15]:
        print("FAIL", f[0], f[1])
        print("   ", str(f[2])[:1200])
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
