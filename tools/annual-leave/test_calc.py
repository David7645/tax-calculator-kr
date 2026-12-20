#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/annual-leave/index.html 의 인라인 JS 를 quickjs 로 실행해 연차수급 계산을 검증한다 (2026-12-20).

DOM 은 최소 스텁으로 대체하고, 입력값을 채운 뒤 이벤트 핸들러(change/input/click)를 호출한다.
기대값은 파이썬에서 같은 산식(근로기준법 제60조, 시행령 제6조·제9조 별표2)으로 독립 계산해 대조한다.
"""
import calendar
import datetime as dt
import json
import math
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/annual-leave/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["hireDate", "baseDate", "basisType", "payType", "monthlyPayField", "monthlyPay", "payChips",
       "hourlyPayField", "hourlyPay", "hourlyChips", "weeklyHours", "dailyHours", "usedDays", "smallBiz",
       "calcBtn", "resetBtn", "resWarning", "resAnnualPay", "resTotalDays", "resUsedDays", "resUnusedDays",
       "resDailyWage", "resHourlyWage", "resMonthlyHours", "resService", "resBaseDays", "resAddedDays",
       "resPartTimeNote", "fService", "fServiceVal", "fTotalDays", "fTotalDaysVal", "fHourlyWage",
       "fHourlyWageVal", "fDailyWage", "fDailyWageVal", "fAnnualPay", "fAnnualPayVal"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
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
var document = { getElementById: function(id){ return __els[id] || null; }, addEventListener: function(){} };
var window = {};
""".replace("__IDS__", json.dumps(IDS))

BOOT = r"""
__els.hireDate.value = '2023-03-02';
__els.baseDate.value = '2026-12-20';
__els.basisType.value = 'hire';
__els.payType.value = 'monthly';
__els.monthlyPay.value = '3,000,000';
__els.hourlyPay.value = '10,700';
__els.weeklyHours.value = '40';
__els.dailyHours.value = '8';
__els.usedDays.value = '0';
__els.smallBiz.checked = false;
"""

HELPERS = r"""
function __fire(el, kind, ev){ if (el.handlers[kind]) el.handlers[kind].call(el, ev); }
function __set(id, val){
  var e = __els[id];
  if (id === 'smallBiz') { e.checked = !!val; }
  else { e.value = String(val); }
  if (e.handlers['change']) e.handlers['change'].call(e, {});
  else if (e.handlers['input']) e.handlers['input'].call(e, {});
}
function __typePay(id, raw){
  var e = __els[id];
  e.value = String(raw);
  if (e.handlers['input']) e.handlers['input'].call(e, {});
  else if (e.handlers['change']) e.handlers['change'].call(e, {});
}
function __calc(){ __els.calcBtn.handlers['click'].call(__els.calcBtn, {}); }
function __reset(){ __els.resetBtn.handlers['click'].call(__els.resetBtn, {}); }
function __chip(kind, val){
  var el = kind === 'pay' ? __els.payChips : __els.hourlyChips;
  el.handlers['click'].call(el, { target: { closest: function(){ return { dataset: { val: String(val) } }; } } });
}
function __state(){
  return JSON.stringify({
    annualPay: __els.resAnnualPay.textContent,
    totalDays: __els.resTotalDays.textContent,
    usedDays: __els.resUsedDays.textContent,
    unusedDays: __els.resUnusedDays.textContent,
    dailyWage: __els.resDailyWage.textContent,
    hourlyWage: __els.resHourlyWage.textContent,
    monthlyHours: __els.resMonthlyHours.textContent,
    service: __els.resService.textContent,
    baseDays: __els.resBaseDays.textContent,
    addedDays: __els.resAddedDays.textContent,
    partTimeNote: __els.resPartTimeNote.textContent,
    warnDisplay: __els.resWarning.style.display,
    warnHtml: __els.resWarning.innerHTML,
    monthlyField: __els.monthlyPayField.style.display,
    hourlyField: __els.hourlyPayField.style.display,
    monthlyPay: __els.monthlyPay.value,
    hourlyPay: __els.hourlyPay.value
  });
}
"""


# ---------- independent reference implementation (Python) ----------

def add_years(d: dt.date, k: int) -> dt.date:
    y = d.year + k
    m = d.month
    day = d.day
    if m == 2 and day == 29 and not calendar.isleap(y):
        day = 28
    return dt.date(y, m, day)


def add_months(d: dt.date, m: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + m
    y, mo = divmod(total, 12)
    mo += 1
    last = calendar.monthrange(y, mo)[1]
    return dt.date(y, mo, min(d.day, last))


def js_round(x: float) -> int:
    return math.floor(x + 0.5)


def round2(x: float) -> float:
    return math.floor(x * 100 + 0.5) / 100


def fmt_won(x: float) -> str:
    return f"{js_round(x):,}원"


def fmt_days(x: float) -> str:
    v = round2(x)
    if abs(v - round(v)) < 1e-9:
        s = f"{int(round(v)):,}"
    else:
        s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return s + "일"


def fmt_num(n: float) -> str:
    return f"{int(n):,}"


def reference(hire: str, base: str, basis="hire", pay="monthly", monthly=3000000, hourly=10700,
              weekly=40, daily=8, used=0.0, small=False):
    h = dt.date.fromisoformat(hire)
    b = dt.date.fromisoformat(base)
    res = {"warnings": []}
    invalid = b < h
    if invalid:
        res["warnings"].append("range")
    if small:
        res["warnings"].append("small")
    if weekly < 15:
        res["warnings"].append("short")

    if weekly < 15:
        monthly_hours = 0
    elif weekly == 40:
        monthly_hours = 209
    else:
        juhu = min(weekly, 40) / 5
        monthly_hours = round2((weekly + juhu) * 365 / 7 / 12)  # round to 0.1 -> round2 wrongly used below
        # JS: Math.round(x*10)/10
        monthly_hours = math.floor(((weekly + juhu) * 365 / 7 / 12) * 10 + 0.5) / 10

    hourly_wage = (monthly / monthly_hours) if (pay == "monthly" and monthly_hours > 0) else (hourly if pay == "hourly" else 0)
    daily_wage = js_round(hourly_wage * daily)

    res.update(dict(monthly_hours=monthly_hours, hourly_wage=hourly_wage, daily_wage=daily_wage))

    if invalid or weekly < 15:
        res.update(annual_pay=0, total_days=0.0, used=used, unused=0.0, service="0년 0개월", base_days=0.0, added_days=0.0)
        return res

    years = 0
    for k in range(0, 61):
        if add_years(h, k) <= b:
            years = k
        else:
            break
    base_year_date = add_years(h, years)
    months = 0
    for m in range(0, 12):
        if add_months(base_year_date, m) <= b:
            months = m
        else:
            break

    base_days = 0.0
    added_days = 0.0
    raw = 0.0
    if basis == "fiscal" and years < 1:
        worked = (dt.date(h.year, 12, 31) - h).days + 1
        raw = round2(15 * worked / 365)
        base_days = raw
    elif years < 1:
        raw = float(min(11, months))
        base_days = raw
    else:
        base_days = 15.0
        added_days = float(math.floor((years - 1) / 2)) if years >= 3 else 0.0
        raw = float(min(25, 15 + int(added_days)))

    total_days = raw
    if weekly < 40:
        hours = math.ceil(raw * (weekly / 40) * 8)
        total_days = round2(hours / daily)

    if used > total_days:
        res["warnings"].append("over")

    unused = round2(max(0.0, total_days - used))
    annual_pay = js_round(unused * daily_wage)

    res.update(dict(annual_pay=annual_pay, total_days=total_days, used=used, unused=unused,
                    service=f"{years}년 {months}개월", base_days=base_days, added_days=added_days,
                    years=years, months=months))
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

    def apply(case):
        """Reset to defaults then apply case inputs via handlers."""
        ctx.eval("__reset()")
        if case.get("pay") == "hourly":
            ctx.eval(f"__set('payType', 'hourly')")
        for k in ("hireDate", "baseDate", "basisType", "weeklyHours", "dailyHours", "usedDays", "smallBiz",
                  "monthlyPay", "hourlyPay"):
            if k in case:
                jsval = json.dumps(case[k])
                ctx.eval(f"__set('{k}', {jsval})")
        ctx.eval("__calc()")

    def expect(case):
        name = case.get("name", "case")
        s = state()
        r = reference(
            case.get("hireDate", "2023-03-02"), case.get("baseDate", "2026-12-20"),
            case.get("basisType", "hire"), case.get("pay", "monthly"),
            case.get("monthly_pay", 3000000), case.get("hourly_pay_num", 10700),
            int(case.get("weeklyHours", 40)), int(case.get("dailyHours", 8)),
            float(case.get("usedDays", 0) or 0), bool(case.get("smallBiz", False)),
        )
        # monthly/hourly pay come in as formatted strings in case dict
        check(f"{name}/annualPay", s["annualPay"] == fmt_won(r["annual_pay"]),
              f"got {s['annualPay']} want {fmt_won(r['annual_pay'])}")
        check(f"{name}/totalDays", s["totalDays"] == fmt_days(r["total_days"]),
              f"got {s['totalDays']} want {fmt_days(r['total_days'])}")
        check(f"{name}/unusedDays", s["unusedDays"] == fmt_days(r["unused"]),
              f"got {s['unusedDays']} want {fmt_days(r['unused'])}")
        check(f"{name}/dailyWage", s["dailyWage"] == fmt_won(r["daily_wage"]),
              f"got {s['dailyWage']} want {fmt_won(r['daily_wage'])}")
        check(f"{name}/hourlyWage", s["hourlyWage"] == fmt_won(r["hourly_wage"]),
              f"got {s['hourlyWage']} want {fmt_won(r['hourly_wage'])}")
        mh = r["monthly_hours"]
        mh_s = f"{mh}시간"
        check(f"{name}/monthlyHours", s["monthlyHours"] == mh_s, f"got {s['monthlyHours']} want {mh_s}")
        if r.get("service"):
            check(f"{name}/service", s["service"] == r["service"], f"got {s['service']} want {r['service']}")
            check(f"{name}/baseDays", s["baseDays"] == fmt_days(r["base_days"]), f"got {s['baseDays']} want {fmt_days(r['base_days'])}")
            check(f"{name}/addedDays", s["addedDays"] == fmt_days(r["added_days"]), f"got {s['addedDays']} want {fmt_days(r['added_days'])}")
        if "range" in r["warnings"]:
            check(f"{name}/warnRange", s["warnDisplay"] == "block" and "기준일" in s["warnHtml"], s["warnHtml"])
        elif "small" in r["warnings"]:
            check(f"{name}/warnSmall", s["warnDisplay"] == "block" and "5인 미만" in s["warnHtml"], s["warnHtml"])
        elif "short" in r["warnings"]:
            check(f"{name}/warnShort", s["warnDisplay"] == "block" and "15시간" in s["warnHtml"], s["warnHtml"])
        elif "over" in r["warnings"]:
            check(f"{name}/warnOver", s["warnDisplay"] == "block" and "초과" in s["warnHtml"], s["warnHtml"])
        else:
            check(f"{name}/noWarn", s["warnDisplay"] == "none", f"display={s['warnDisplay']} html={s['warnHtml']}")
        return s

    # 1) page-load default state (script already calculated on load)
    r = reference("2023-03-02", "2026-12-20")
    s = state()
    check("load/annualPay", s["annualPay"] == fmt_won(r["annual_pay"]), f"{s['annualPay']} vs {fmt_won(r['annual_pay'])}")
    check("load/totalDays", s["totalDays"] == "16일", s["totalDays"])
    check("load/service", s["service"] == "3년 9개월", s["service"])
    check("load/addedDays", s["addedDays"] == "1일", s["addedDays"])
    print("default:", s["annualPay"], s["totalDays"], s["dailyWage"], s["hourlyWage"], s["service"])

    cases = [
        dict(name="hire_default", hireDate="2023-03-02", baseDate="2026-12-20"),
        dict(name="under1y_3m", hireDate="2026-09-01", baseDate="2026-12-20"),
        dict(name="under1y_cap11", hireDate="2025-12-25", baseDate="2026-12-20"),
        dict(name="year1_exact", hireDate="2025-12-20", baseDate="2026-12-20"),
        dict(name="year1_nextday_minus", hireDate="2025-12-21", baseDate="2026-12-20"),
        dict(name="year2", hireDate="2024-12-20", baseDate="2026-12-20"),
        dict(name="year3", hireDate="2023-12-20", baseDate="2026-12-20"),
        dict(name="year4", hireDate="2022-12-20", baseDate="2026-12-20"),
        dict(name="year5", hireDate="2021-12-20", baseDate="2026-12-20"),
        dict(name="year10", hireDate="2016-12-20", baseDate="2026-12-20"),
        dict(name="year21_cap25", hireDate="2005-12-20", baseDate="2026-12-20"),
        dict(name="year31_cap25", hireDate="1995-01-01", baseDate="2026-12-20"),
        dict(name="used_2.5", hireDate="2023-03-02", baseDate="2026-12-20", usedDays="2.5"),
        dict(name="used_over", hireDate="2026-11-20", baseDate="2026-12-20", usedDays="3"),
        dict(name="hourly_mode", pay="hourly", hireDate="2023-03-02", baseDate="2026-12-20"),
        dict(name="hourly_2026", pay="hourly", hireDate="2023-03-02", baseDate="2026-12-20", hourlyPay="10,320"),
        dict(name="parttime_20h_4h", hireDate="2023-03-02", baseDate="2026-12-20", weeklyHours="20", dailyHours="4", monthlyPay="2,000,000"),
        dict(name="parttime_15h_8h", hireDate="2023-03-02", baseDate="2026-12-20", weeklyHours="15", dailyHours="8", monthlyPay="1,500,000"),
        dict(name="parttime_25h_5h", hireDate="2022-03-02", baseDate="2026-12-20", weeklyHours="25", dailyHours="5", monthlyPay="2,500,000"),
        dict(name="fiscal_firstyear", hireDate="2026-05-10", baseDate="2026-12-20", basisType="fiscal"),
        dict(name="fiscal_later", hireDate="2023-03-02", baseDate="2026-12-20", basisType="fiscal"),
        dict(name="fiscal_crossyear", hireDate="2026-11-01", baseDate="2027-03-01", basisType="fiscal"),
        dict(name="fiscal_jan1_hire", hireDate="2026-01-01", baseDate="2026-12-31", basisType="fiscal"),
        dict(name="small_biz", smallBiz=True),
        dict(name="invalid_range", hireDate="2026-12-25", baseDate="2026-12-20"),
        dict(name="feb29_hire", hireDate="2024-02-29", baseDate="2025-02-28"),
        dict(name="feb29_hire_nextday", hireDate="2024-02-29", baseDate="2025-03-01"),
        dict(name="monthend_1", hireDate="2026-01-31", baseDate="2026-03-30"),
        dict(name="monthend_2", hireDate="2026-01-31", baseDate="2026-03-31"),
        dict(name="dec31_to_jan1", hireDate="2026-01-01", baseDate="2026-12-31"),
        dict(name="jan1_newyear", hireDate="2026-01-01", baseDate="2027-01-01"),
        dict(name="high_pay_10m", monthlyPay="10,000,000"),
        dict(name="hourly_low_daily6", pay="hourly", hourlyPay="10,700", dailyHours="6", weeklyHours="30", hireDate="2023-03-02", baseDate="2026-12-20"),
    ]

    for c in cases:
        # map python-ish numeric helper keys for the reference
        if "monthlyPay" in c:
            c["monthly_pay"] = int(str(c["monthlyPay"]).replace(",", ""))
        if "hourlyPay" in c:
            c["hourly_pay_num"] = int(str(c["hourlyPay"]).replace(",", ""))
        apply(c)
        expect(c)

    # chips / mode toggle / comma formatting
    ctx.eval("__reset()")
    ctx.eval("__chip('pay', 5000000)")
    s = state()
    check("chip_pay500", s["monthlyPay"] == "5,000,000", s["monthlyPay"])
    r = reference("2023-03-02", "2026-12-20", monthly=5000000)
    check("chip_pay500_annual", s["annualPay"] == fmt_won(r["annual_pay"]), f"{s['annualPay']} vs {fmt_won(r['annual_pay'])}")

    ctx.eval("__set('payType', 'hourly')")
    s = state()
    check("toggle_hourly", s["monthlyField"] == "none" and s["hourlyField"] == "", f"{s['monthlyField']}/{s['hourlyField']}")
    ctx.eval("__chip('hourly', 10320)")
    s = state()
    check("chip_hourly10320", s["hourlyPay"] == "10,320", s["hourlyPay"])
    r = reference("2023-03-02", "2026-12-20", pay="hourly", hourly=10320)
    check("chip_hourly_annual", s["annualPay"] == fmt_won(r["annual_pay"]), f"{s['annualPay']} vs {fmt_won(r['annual_pay'])}")
    ctx.eval("__set('payType', 'monthly')")
    s = state()
    check("toggle_monthly", s["monthlyField"] == "" and s["hourlyField"] == "none", f"{s['monthlyField']}/{s['hourlyField']}")

    ctx.eval("__typePay('monthlyPay', '4500000')")
    s = state()
    check("comma_format", s["monthlyPay"] == "4,500,000", s["monthlyPay"])

    # reset restores defaults
    ctx.eval("__reset()")
    s = state()
    r = reference("2023-03-02", "2026-12-20")
    check("reset/annualPay", s["annualPay"] == fmt_won(r["annual_pay"]), s["annualPay"])
    check("reset/monthlyPay", s["monthlyPay"] == "3,000,000", s["monthlyPay"])
    check("reset/baseDate", ctx.eval("__els.baseDate.value") == "2026-12-20", ctx.eval("__els.baseDate.value"))
    check("reset/payType", ctx.eval("__els.payType.value") == "monthly", ctx.eval("__els.payType.value"))

    print(f"passed {passed}, failed {len(failures)}")
    for f in failures[:40]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
