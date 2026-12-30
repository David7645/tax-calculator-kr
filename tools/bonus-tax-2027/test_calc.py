#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/bonus-tax-2027/index.html 인라인 JS 를 quickjs 로 실행해 2027년 성과급·상여금 세금 계산을 검증한다 (2026-12-30).

기준: 소득세법 제136조(상여 등에 대한 징수세액), 시행령 제195조(상여등에 관한 원천징수),
시행령 제194조(근로소득 간이세액표의 적용, 80·100·120% 비율), 2027년 4대보험 요율
(국민연금 근로자 5.0%·기준소득월액 410,000~6,590,000원, 건강보험 3.595%, 장기요양 0.4997%, 고용보험 0.9%).
"""
import json
import math
import random
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/bonus-tax-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["payType", "bonus", "months", "salary", "deps", "pct",
       "calcBtn", "resetBtn", "ex1Btn", "ex2Btn", "resWarn",
       "resNet", "resBonus", "resMode", "resMonthlyBonus", "resMonthlySalary",
       "resMonthlyTax", "resTotalTax", "resAlready", "resWithholding", "resLocal",
       "resPension", "resHealth", "resCare", "resEmploy", "resInsurance",
       "resDeduction", "resNote"]

RES_IDS = ["resNet", "resBonus", "resMode", "resMonthlyBonus", "resMonthlySalary",
           "resMonthlyTax", "resTotalTax", "resAlready", "resWithholding", "resLocal",
           "resPension", "resHealth", "resCare", "resEmploy", "resInsurance",
           "resDeduction"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', textContent:'', disabled:false, style:{}, handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__els.payType.value = "period";
__els.bonus.value = "6,000,000";
__els.months.value = "12";
__els.salary.value = "3,500,000";
__els.deps.value = "1";
__els.pct.value = "100";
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
function __state(){
  var o = {};
  __RES_IDS__.forEach(function(id){ o[id] = __els[id].textContent; });
  o['resWarn'] = __els['resWarn'].textContent;
  return JSON.stringify(o);
}
function __set(o){
  __els.payType.value = String(o.payType);
  __els.bonus.value = String(o.bonus);
  __els.months.value = String(o.months);
  __els.salary.value = String(o.salary);
  __els.deps.value = String(o.deps);
  __els.pct.value = String(o.pct);
  __fire('calcBtn', 'click');
}
function __btn(id){ __fire(id, 'click'); }
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE.replace("__IDS__", json.dumps(IDS)))
ctx.eval(code)
ctx.eval(BOOT.replace("__RES_IDS__", json.dumps(RES_IDS)))


def fmt(n):
    return "{:,}".format(int(math.floor(n + 0.5)))


def won(n):
    return fmt(n) + "원"


def floor10(x):
    return int(math.floor(x / 10.0)) * 10


def floor1000(x):
    return int(math.floor(x / 1000.0)) * 1000


def labor_income_deduction(gross):
    if gross <= 5000000:
        return gross * 0.7
    if gross <= 15000000:
        return 3500000 + (gross - 5000000) * 0.4
    if gross <= 45000000:
        return 7500000 + (gross - 15000000) * 0.15
    if gross <= 100000000:
        return 12000000 + (gross - 45000000) * 0.05
    return 14750000 + (gross - 100000000) * 0.02


def basic_tax(a):
    if a <= 14000000:
        return a * 0.06
    if a <= 50000000:
        return a * 0.15 - 1260000
    if a <= 88000000:
        return a * 0.24 - 5760000
    if a <= 150000000:
        return a * 0.35 - 15440000
    if a <= 300000000:
        return a * 0.38 - 19940000
    if a <= 500000000:
        return a * 0.40 - 25940000
    if a <= 1000000000:
        return a * 0.42 - 35940000
    return a * 0.45 - 65940000


def earned_tax_credit(tax, gross):
    if tax <= 1300000:
        c = tax * 0.55
    else:
        c = 715000 + (tax - 1300000) * 0.30
    if gross <= 33000000:
        limit = 740000
    elif gross <= 70000000:
        limit = 660000
    elif gross <= 120000000:
        limit = 500000
    else:
        limit = min(500000, 200000 + (gross - 120000000) * 0.05)
    return min(c, limit)


def monthly_withholding(monthly_pay, deps, pct):
    gross = monthly_pay * 12
    ded = labor_income_deduction(gross)
    income = gross - ded
    basic = 1500000 * max(1, deps)
    pension_monthly = min(6590000, max(410000, monthly_pay))
    pension_ded = floor10(pension_monthly * 0.05) * 12
    tax_base = max(0, floor1000(income - basic - pension_ded))
    tax = basic_tax(tax_base)
    credit = earned_tax_credit(tax, gross)
    decided = max(0, tax - credit)
    monthly = decided / 12
    return floor10(monthly * (pct / 100.0))


MODE = {
    "period": "지급대상기간 있음",
    "noperiod": "지급대상기간 없음",
    "retained": "잉여금 처분 (기본세율)",
}


def parse(o):
    t = o["payType"]
    bonus = max(0, int(re.sub(r"[^0-9]", "", str(o["bonus"])) or 0))
    months_raw = int(re.sub(r"[^0-9]", "", str(o["months"])) or 0)
    months = min(12, max(1, months_raw or 1))
    salary = max(0, int(re.sub(r"[^0-9]", "", str(o["salary"])) or 0))
    deps = max(1, int(re.sub(r"[^0-9]", "", str(o["deps"])) or 1))
    pct = float(o["pct"]) if str(o["pct"]) else 100
    return t, bonus, months_raw, months, salary, deps, pct


def warn_text(t, bonus, months_raw, salary):
    w = []
    if bonus <= 0:
        w.append("상여금 총액을 입력해 주세요.")
    if salary <= 0:
        w.append("상여 제외 월평균 급여액을 입력해 주세요.")
    if months_raw > 12:
        w.append("지급대상기간은 1년(12개월)을 넘으면 12개월로 봅니다(소득세법 제136조 제3호).")
    if t == "retained":
        w.append("잉여금 처분 상여는 기본세율로 계산하며, 급여와 합산하지 않습니다.")
    return " ".join(w)


def model(o):
    t, bonus, months_raw, months, salary, deps, pct = parse(o)
    n = 1 if t == "retained" else months
    monthly_bonus = bonus if t == "retained" else bonus / n
    monthly_salary = salary + monthly_bonus
    if t == "retained":
        tax_full = floor10(basic_tax(bonus))
        total_tax, already, withholding = tax_full, 0, max(0, tax_full)
        monthly_tax = "-"
    else:
        t_together = monthly_withholding(monthly_salary, deps, pct)
        t_base = monthly_withholding(salary, deps, pct)
        total_tax = t_together * n
        already = t_base * n
        withholding = max(0, total_tax - already)
        monthly_tax = won(t_together)
    local_tax = floor10(withholding * 0.1)

    annual_pay = salary * 12 + bonus
    base_monthly = min(6590000, max(410000, annual_pay / 12.0))
    annual_pension = floor10(base_monthly * 0.05) * 12
    base_salary = min(6590000, max(410000, salary))
    annual_pension_salary = floor10(base_salary * 0.05) * 12
    pension = max(0, annual_pension - annual_pension_salary)
    health = floor10(bonus * 0.03595)
    care = floor10(bonus * 0.004997)
    employ = floor10(bonus * 0.009)
    insurance = pension + health + care + employ
    deduction = withholding + local_tax + insurance
    net = max(0, bonus - deduction)
    mode = MODE[t] + (" (" + str(n) + "개월)" if t != "retained" else "")
    return {
        "resWarn": warn_text(t, bonus, months_raw, salary),
        "resNet": won(net), "resBonus": won(bonus), "resMode": mode,
        "resMonthlyBonus": won(monthly_bonus), "resMonthlySalary": won(monthly_salary),
        "resMonthlyTax": monthly_tax, "resTotalTax": won(total_tax),
        "resAlready": won(already), "resWithholding": won(withholding),
        "resLocal": won(local_tax), "resPension": won(pension),
        "resHealth": won(health), "resCare": won(care), "resEmploy": won(employ),
        "resInsurance": won(insurance), "resDeduction": won(deduction),
    }


passed = 0
failed = 0
failures = []


def run_js(o):
    ctx.eval("__set(%s)" % json.dumps(o))
    return json.loads(ctx.eval("__state()"))


def check(name, o, expect=None):
    global passed, failed
    got = run_js(o)
    exp = expect if expect is not None else model(o)
    keys = ["resWarn"] + RES_IDS
    diff = {k: (got.get(k), exp.get(k)) for k in keys if got.get(k) != exp.get(k)}
    if not diff:
        passed += 1
    else:
        failed += 1
        if len(failures) < 40:
            failures.append((name, o, diff))
    return got


def main():
    global passed, failed

    # 0) 초기 로드 = 예시 1
    st = json.loads(ctx.eval("__state()"))
    exp = model({"payType": "period", "bonus": "6,000,000", "months": "12",
                 "salary": "3,500,000", "deps": "1", "pct": "100"})
    d = {k: (st.get(k), exp.get(k)) for k in ["resWarn"] + RES_IDS if st.get(k) != exp.get(k)}
    if not d:
        passed += 1
    else:
        failed += 1
        failures.append(("initial", {}, d))

    # 1) 예시 버튼
    ctx.eval("__btn('ex2Btn')")
    st2 = json.loads(ctx.eval("__state()"))
    exp2 = model({"payType": "noperiod", "bonus": "2,000,000", "months": "6",
                  "salary": "4,000,000", "deps": "1", "pct": "100"})
    d = {k: (st2.get(k), exp2.get(k)) for k in ["resWarn"] + RES_IDS if st2.get(k) != exp2.get(k)}
    if not d:
        passed += 1
    else:
        failed += 1
        failures.append(("ex2Btn", {}, d))
    ctx.eval("__btn('ex1Btn')")

    # 2) 대표 케이스
    cases = [
        {"payType": "period", "bonus": "6,000,000", "months": "12", "salary": "3,500,000", "deps": "1", "pct": "100"},
        {"payType": "period", "bonus": "10,000,000", "months": "12", "salary": "5,000,000", "deps": "2", "pct": "100"},
        {"payType": "noperiod", "bonus": "2,000,000", "months": "6", "salary": "4,000,000", "deps": "1", "pct": "100"},
        {"payType": "period", "bonus": "3,000,000", "months": "3", "salary": "3,000,000", "deps": "1", "pct": "80"},
        {"payType": "period", "bonus": "3,000,000", "months": "3", "salary": "3,000,000", "deps": "1", "pct": "120"},
        {"payType": "retained", "bonus": "20,000,000", "months": "12", "salary": "4,000,000", "deps": "1", "pct": "100"},
        {"payType": "period", "bonus": "1,000,000", "months": "12", "salary": "2,000,000", "deps": "1", "pct": "100"},
        {"payType": "period", "bonus": "0", "months": "12", "salary": "3,000,000", "deps": "1", "pct": "100"},
        {"payType": "period", "bonus": "6,000,000", "months": "18", "salary": "3,000,000", "deps": "1", "pct": "100"},
        {"payType": "period", "bonus": "5,000,000", "months": "12", "salary": "9,000,000", "deps": "4", "pct": "100"},
        {"payType": "period", "bonus": "30,000,000", "months": "12", "salary": "12,000,000", "deps": "3", "pct": "100"},
    ]
    for i, c in enumerate(cases):
        check("case-%d" % i, c)

    # 3) 무작위 1,500건
    rnd = random.Random(20261230)
    for i in range(1500):
        t = rnd.choice(["period", "period", "noperiod", "retained"])
        bonus = rnd.choice([0, 500000, 1000000, 1500000, 2000000, 3000000, 4000000, 5000000,
                            6000000, 8000000, 10000000, 15000000, 20000000, 30000000, 50000000])
        months = rnd.randint(1, 12)
        salary = rnd.choice([1500000, 2000000, 2500000, 3000000, 3500000, 4000000, 5000000,
                             6000000, 7000000, 9000000, 12000000, 20000000])
        deps = rnd.choice([1, 1, 2, 3, 4, 5])
        pct = rnd.choice(["80", "100", "100", "120"])
        check("random-%d" % i, {"payType": t, "bonus": "{:,}".format(bonus), "months": str(months),
                                "salary": "{:,}".format(salary), "deps": str(deps), "pct": pct})

    print("passed %d / %d, failed %d" % (passed, passed + failed, failed))
    for f in failures[:15]:
        print("FAIL", f[0], f[1])
        print("   ", str(f[2])[:1200])
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
