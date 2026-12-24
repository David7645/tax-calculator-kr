#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/social-insurance-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 4대보험 계산을 검증한다 (2026-12-24).

DOM 은 최소 스텁으로 대체하고 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 같은 산식(2027년 국민연금 10.0%·건강보험 7.19%·장기요양 건보료의 13.90%·고용보험 1.8%,
2026년 국민연금 9.5%·장기요양 13.14%, 기준소득월액 41만~659만, 10원 미만 절사·고용/산재 1원 미만 절사)으로
Decimal 로 독립 계산해 대조한다.
"""
import json
import re
import sys
from decimal import Decimal, ROUND_DOWN

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/social-insurance-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

INDUSTRIES = [
    ("185.6", "석탄광업 및 채석업 (18.56%)"), ("57.6", "석회석·금속·비금속·기타광업 (5.76%)"),
    ("16.6", "식료품 제조업 (1.66%)"), ("11.6", "섬유 및 섬유제품 제조업 (1.16%)"),
    ("20.6", "목재 및 종이제품 제조업 (2.06%)"), ("9.6", "출판·인쇄·제본업 (0.96%)"),
    ("13.6", "화학 및 고무제품 제조업 (1.36%)"), ("7.6", "의약품·화장품·연탄·석유제품 제조업 (0.76%)"),
    ("13.6", "기계기구·금속·비금속광물제품 제조업 (1.36%)"), ("10.6", "금속제련업 (1.06%)"),
    ("6.6", "전기기계기구·정밀기구·전자제품 제조업 (0.66%)"), ("24.6", "선박건조 및 수리업 (2.46%)"),
    ("12.6", "수제품 및 기타제품 제조업 (1.26%)"), ("7.6", "전기·가스·증기·수도사업 (0.76%)"),
    ("35.6", "건설업 (3.56%)"), ("8.6", "철도·항공·창고·운수관련서비스업 (0.86%)"),
    ("18.6", "육상 및 수상운수업 (1.86%)"), ("9.6", "통신업 (0.96%)"),
    ("58.6", "임업 (5.86%)"), ("27.6", "어업 (2.76%)"), ("20.6", "농업 (2.06%)"),
    ("8.6", "시설관리 및 사업지원 서비스업 (0.86%)"), ("8.6", "기타의 각종사업 (0.86%)"),
    ("6.6", "전문·보건·교육·여가관련 서비스업 (0.66%)"), ("8.6", "도소매·음식·숙박업 (0.86%)"),
    ("7.6", "부동산 및 임대업 (0.76%)"), ("9.6", "국가 및 지방자치단체의 사업 (0.96%)"),
    ("5.6", "금융 및 보험업 (0.56%)"), ("14.6", "해외파견자 (1.46%)"),
]
OPTIONS_JS = json.dumps([{"value": v, "textContent": t} for v, t in INDUSTRIES], ensure_ascii=False)

IDS = ["salary", "companySize", "industry", "injRate", "calcBtn", "resetBtn", "resWarn", "resNote",
       "resCompareNote", "resNpsEmp", "resHealthEmp", "resLtciEmp", "resEiEmp", "resEmpTotal",
       "resEmpTotalYear", "resNpsEmpr", "resHealthEmpr", "resLtciEmpr", "resEiEmpr", "resInjEmpr",
       "resEmprTotal", "resTotalCost", "res26Total", "res27Total", "resDiffMonth", "resDiffYear",
       "res26Nps", "res27Nps", "res26Health", "res27Health", "res26Ltci", "res27Ltci", "res26Ei",
       "res27Ei", "industryTableBody"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'', className:'',
  style:{ display:'' }, handlers:{}, options:[],
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__els.industry.options = __OPTIONS__;
__els.industry.value = '8.6';
__els.companySize.value = 'under150';
Number.prototype.toLocaleString = function(){
  var n = Number(this);
  var neg = n < 0; if (neg) n = -n;
  var s = String(Math.trunc(n));
  var parts = s.split('.');
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + parts.join('.');
};
var document = {
  getElementById: function(id){ return __els[id] || null; },
  addEventListener: function(){}
};
var window = {};
""".replace("__IDS__", json.dumps(IDS)).replace("__OPTIONS__", OPTIONS_JS)

BOOT = r"""
__els.salary.value = '3,000,000';
__els.companySize.value = 'under150';
__els.industry.value = '8.6';
__els.injRate.value = '';
"""

HELPERS = r"""
function __type(id, raw){
  var e = __els[id];
  e.value = String(raw);
  var h = e.handlers['input'] || e.handlers['change'];
  if (h) h.call(e, {});
}
function __set(id, val){
  var e = __els[id];
  e.value = String(val);
  var h = e.handlers['change'] || e.handlers['input'];
  if (h) h.call(e, {});
}
function __calc(){ __els.calcBtn.handlers['click'].call(__els.calcBtn, {}); }
function __reset(){ __els.resetBtn.handlers['click'].call(__els.resetBtn, {}); }
function __state(){
  var out = {};
  __IDS__.forEach(function(id){ out[id] = __els[id].textContent; });
  out.__salary = __els.salary.value;
  out.__companySize = __els.companySize.value;
  out.__industry = __els.industry.value;
  out.__injRate = __els.injRate.value;
  out.__diffMonthClass = __els.resDiffMonth.className;
  out.__tableHtml = __els.industryTableBody.innerHTML;
  out.__industryCount = __els.industry.options.length;
  return JSON.stringify(out);
}
""".replace("__IDS__", json.dumps(IDS))

D = Decimal


def floor10(n):
    return int((D(n) / 10).to_integral_value(rounding=ROUND_DOWN) * 10)


def floor1(n):
    return int(D(n).to_integral_value(rounding=ROUND_DOWN))


COMPANY = {"under150": D("0.0025"), "priority": D("0.0045"), "mid": D("0.0065"), "large": D("0.0085")}
COMPANY_LABEL = {"under150": "고용안정 0.25%", "priority": "고용안정 0.45%", "mid": "고용안정 0.65%", "large": "고용안정 0.85%"}


def ref_calc(salary, size, inj_permille, year):
    salary = D(salary)
    base = min(D(6590000), max(D(410000), D((int(salary) // 1000) * 1000)))
    if year == 2027:
        nps_rate, ltci_ratio = D("0.10"), D("0.1390")
    else:
        nps_rate, ltci_ratio = D("0.095"), D("0.1314")
    nps_total = floor10(base * nps_rate)
    nps_emp = int(nps_total // 2)
    health_emp = floor10(salary * D("0.0719") * D("0.5"))
    ltci_emp = floor10(D(health_emp) * ltci_ratio)
    ei_emp = floor1(salary * D("0.018") * D("0.5"))
    ei_stab = floor1(salary * COMPANY[size])
    ei_empr = ei_emp + ei_stab
    inj_empr = floor1(salary * D(str(inj_permille)) / D(1000))
    emp_total = nps_emp + health_emp + ltci_emp + ei_emp
    empr_total = nps_emp + health_emp + ltci_emp + ei_empr + inj_empr
    return {
        "base": int(base), "nps": nps_emp, "health": health_emp, "ltci": ltci_emp, "ei": ei_emp,
        "empTotal": emp_total, "empYear": emp_total * 12,
        "npsEmpr": nps_emp, "healthEmpr": health_emp, "ltciEmpr": ltci_emp, "eiEmpr": ei_empr,
        "injEmpr": inj_empr, "emprTotal": empr_total, "totalCost": int(salary) + empr_total,
    }


def fmt(n):
    return f"{int(n):,}원"


def fmt_diff(n):
    if n == 0:
        return "0원"
    return ("+" if n > 0 else "-") + fmt(abs(n))


def ref_note(salary, size, inj_permille, r27):
    salary = int(salary)
    inj_txt = str(int(inj_permille)) if float(inj_permille).is_integer() else str(inj_permille)
    parts = [f"기준소득월액 {fmt(r27['base'])}(상한 659만·하한 41만 적용) · {COMPANY_LABEL[size]} · 산재 {inj_txt}‰"]
    if salary > 6590000:
        parts.append("국민연금은 기준소득월액 상한 6,590,000원 기준으로 계산됩니다.")
    elif salary < 410000:
        parts.append("국민연금은 기준소득월액 하한 410,000원 기준으로 계산됩니다.")
    parts.append("고용보험 실업급여 2.0% 개정안이 시행되면 근로자·사업주 각 0.1%p(월 보수 3,000,000원 기준 각 3,000원)가 추가됩니다.")
    return "\n".join(parts)


def ref_compare_note(salary, y26, y27):
    dn = y27["nps"] - y26["nps"]
    dh = y27["health"] - y26["health"]
    dl = y27["ltci"] - y26["ltci"]
    de = y27["ei"] - y26["ei"]
    return f"국민연금 {fmt_diff(dn)} · 장기요양 {fmt_diff(dl)} · 건강보험 {fmt_diff(dh)} · 고용보험 {fmt_diff(de)} / 월 보수 {fmt(salary)} 기준"


def num(s):
    return int(s.replace(",", "").replace("원", "")) if s not in ("—", "") else None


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

    def verify(tag, salary, size, inj, displayed_salary=None):
        s = state()
        y26 = ref_calc(salary, size, inj, 2026)
        y27 = ref_calc(salary, size, inj, 2027)
        check(tag + "/nps", s["resNpsEmp"] == fmt(y27["nps"]), f"{s['resNpsEmp']} != {fmt(y27['nps'])}")
        check(tag + "/health", s["resHealthEmp"] == fmt(y27["health"]), f"{s['resHealthEmp']} != {fmt(y27['health'])}")
        check(tag + "/ltci", s["resLtciEmp"] == fmt(y27["ltci"]), f"{s['resLtciEmp']} != {fmt(y27['ltci'])}")
        check(tag + "/ei", s["resEiEmp"] == fmt(y27["ei"]), f"{s['resEiEmp']} != {fmt(y27['ei'])}")
        check(tag + "/empTotal", s["resEmpTotal"] == fmt(y27["empTotal"]), f"{s['resEmpTotal']} != {fmt(y27['empTotal'])}")
        check(tag + "/empYear", s["resEmpTotalYear"] == fmt(y27["empYear"]), f"{s['resEmpTotalYear']} != {fmt(y27['empYear'])}")
        check(tag + "/npsEmpr", s["resNpsEmpr"] == fmt(y27["npsEmpr"]), s["resNpsEmpr"])
        check(tag + "/healthEmpr", s["resHealthEmpr"] == fmt(y27["healthEmpr"]), s["resHealthEmpr"])
        check(tag + "/ltciEmpr", s["resLtciEmpr"] == fmt(y27["ltciEmpr"]), s["resLtciEmpr"])
        check(tag + "/eiEmpr", s["resEiEmpr"] == fmt(y27["eiEmpr"]), f"{s['resEiEmpr']} != {fmt(y27['eiEmpr'])}")
        check(tag + "/injEmpr", s["resInjEmpr"] == fmt(y27["injEmpr"]), f"{s['resInjEmpr']} != {fmt(y27['injEmpr'])}")
        check(tag + "/emprTotal", s["resEmprTotal"] == fmt(y27["emprTotal"]), f"{s['resEmprTotal']} != {fmt(y27['emprTotal'])}")
        check(tag + "/totalCost", s["resTotalCost"] == fmt(y27["totalCost"]), f"{s['resTotalCost']} != {fmt(y27['totalCost'])}")
        check(tag + "/26Total", s["res26Total"] == fmt(y26["empTotal"]), f"{s['res26Total']} != {fmt(y26['empTotal'])}")
        check(tag + "/27Total", s["res27Total"] == fmt(y27["empTotal"]), s["res27Total"])
        dm = y27["empTotal"] - y26["empTotal"]
        check(tag + "/diffMonth", s["resDiffMonth"] == fmt_diff(dm), f"{s['resDiffMonth']} != {fmt_diff(dm)}")
        check(tag + "/diffYear", s["resDiffYear"] == fmt_diff(dm * 12), f"{s['resDiffYear']} != {fmt_diff(dm * 12)}")
        check(tag + "/26Nps", s["res26Nps"] == fmt(y26["nps"]), s["res26Nps"])
        check(tag + "/27Nps", s["res27Nps"] == fmt(y27["nps"]), s["res27Nps"])
        check(tag + "/26Health", s["res26Health"] == fmt(y26["health"]), s["res26Health"])
        check(tag + "/27Health", s["res27Health"] == fmt(y27["health"]), s["res27Health"])
        check(tag + "/26Ltci", s["res26Ltci"] == fmt(y26["ltci"]), s["res26Ltci"])
        check(tag + "/27Ltci", s["res27Ltci"] == fmt(y27["ltci"]), s["res27Ltci"])
        check(tag + "/26Ei", s["res26Ei"] == fmt(y26["ei"]), s["res26Ei"])
        check(tag + "/27Ei", s["res27Ei"] == fmt(y27["ei"]), s["res27Ei"])
        check(tag + "/note", s["resNote"] == ref_note(salary, size, inj, y27), repr(s["resNote"]))
        check(tag + "/compareNote", s["resCompareNote"] == ref_compare_note(salary, y26, y27), repr(s["resCompareNote"]))
        check(tag + "/warn", s["resWarn"] == "", repr(s["resWarn"]))
        if displayed_salary is not None:
            check(tag + "/salaryFmt", s["__salary"] == displayed_salary, f"{s['__salary']} != {displayed_salary}")
        return s

    # 1) page-load default: 3,000,000 / under150 / 기타의 각종사업 8.6‰
    s = verify("load", 3000000, "under150", 8.6, "3,000,000")
    check("load/count", s["__industryCount"] == 29, s["__industryCount"])
    check("load/table", "건설업" in s["__tableHtml"] and "35.6" in s["__tableHtml"] and "18.56%" in s["__tableHtml"], s["__tableHtml"][:120])
    check("load/diffClass", s["__diffMonthClass"] == "k-val diff", s["__diffMonthClass"])
    print("default:", s["resEmpTotal"], "| 2026:", s["res26Total"], "| diff:", s["resDiffMonth"], "/", s["resDiffYear"],
          "| empr:", s["resEmprTotal"], "| cost:", s["resTotalCost"])

    # 2) matrix: salary x company size x inj rate
    salaries = [410000, 1000000, 2000000, 2500000, 2537000, 3000000, 3333333, 4000000, 5000000, 6590000, 6600000, 10000000, 123456]
    for sal in salaries:
        for size, rate in COMPANY.items():
            ctx.eval("__reset()")
            ctx.eval(f"__type('salary', '{sal}')")
            ctx.eval(f"__set('companySize', '{size}')")
            verify(f"sal{sal}/{size}", sal, size, 8.6, f"{sal:,}")

    # 3) industry selection + direct injection rate
    for val in ["5.6", "35.6", "185.6", "14.6", "0"]:
        ctx.eval("__reset()")
        ctx.eval(f"__set('industry', '{val}')")
        verify(f"ind{val}", 3000000, "under150", float(val))
    ctx.eval("__reset()")
    ctx.eval("__type('injRate', '35.6')")
    verify("inj35.6", 3000000, "under150", 35.6)
    check("inj35.6/override", state()["resInjEmpr"] == "106,800원", state()["resInjEmpr"])
    ctx.eval("__reset()")
    ctx.eval("__set('industry', '5.6')")
    ctx.eval("__type('injRate', '35.6')")
    verify("injOverrideIndustry", 3000000, "under150", 35.6)

    # 4) invalid inputs -> warn and dashes
    for bad in ["", "0", "abc"]:
        ctx.eval("__reset()")
        ctx.eval(f"__type('salary', {json.dumps(bad)})")
        s = state()
        tag = f"badsalary[{bad}]"
        check(tag + "/warn", s["resWarn"] == "월 보수를 0보다 큰 숫자로 입력해 주세요.(예: 3,000,000)", repr(s["resWarn"]))
        check(tag + "/dash", all(s[k] == "—" for k in ["resEmpTotal", "resEmprTotal", "res26Total", "res27Total", "resDiffMonth", "resNpsEmp", "resInjEmpr"]), str({k: s[k] for k in ["resEmpTotal", "resEmprTotal"]}))
        check(tag + "/notesEmpty", s["resNote"] == "" and s["resCompareNote"] == "", repr(s["resNote"]))
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '-100')")
    check("strip/minus", state()["__salary"] == "100", state()["__salary"])
    verify("strip/minusCalc", 100, "under150", 8.6, "100")
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '1e5')")
    check("strip/exp", state()["__salary"] == "15", state()["__salary"])
    ctx.eval("__reset()")
    ctx.eval("__type('salary', 'abc')")
    check("strip/abc", state()["__salary"] == "", repr(state()["__salary"]))

    for bad in ["abc", "-1", "301", "300.5"]:
        ctx.eval("__reset()")
        ctx.eval(f"__type('injRate', {json.dumps(bad)})")
        s = state()
        tag = f"badinj[{bad}]"
        check(tag + "/warn", s["resWarn"] == "산재보험료율은 0~300 사이 숫자(1,000분율)로 입력해 주세요.", repr(s["resWarn"]))
        check(tag + "/dash", s["resEmpTotal"] == "—" and s["resInjEmpr"] == "—", s["resEmpTotal"])
    ctx.eval("__reset()")
    ctx.eval("__type('injRate', '300')")
    verify("inj300", 3000000, "under150", 300.0)

    # 5) note boundary messages
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '7000000')")
    s = state()
    check("upper/note", "국민연금은 기준소득월액 상한 6,590,000원 기준으로 계산됩니다." in s["resNote"], s["resNote"])
    check("upper/nps", s["resNpsEmp"] == "329,500원", s["resNpsEmp"])
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '300000')")
    s = state()
    check("lower/note", "국민연금은 기준소득월액 하한 410,000원 기준으로 계산됩니다." in s["resNote"], s["resNote"])
    check("lower/nps", s["resNpsEmp"] == "20,500원", s["resNpsEmp"])
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '410000')")
    s = state()
    check("atLower/noLowerMsg", "하한 410,000원 기준으로 계산됩니다" not in s["resNote"], s["resNote"])
    check("atLower/nps", s["resNpsEmp"] == "20,500원", s["resNpsEmp"])
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '6590000')")
    s = state()
    check("atUpper/noUpperMsg", "상한 6,590,000원 기준으로 계산됩니다" not in s["resNote"], s["resNote"])
    check("atUpper/nps", s["resNpsEmp"] == "329,500원", s["resNpsEmp"])

    # 6) typing formats commas + recalcs
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '2500000')")
    s = state()
    check("typing/comma", s["__salary"] == "2,500,000", s["__salary"])
    check("typing/total", s["resEmpTotal"] == fmt(ref_calc(2500000, "under150", 8.6, 2027)["empTotal"]), s["resEmpTotal"])
    ctx.eval("__type('salary', '3,000,000')")
    check("typing/comma2", state()["__salary"] == "3,000,000", state()["__salary"])

    # 7) calc button + reset behaviour
    ctx.eval("__reset()")
    ctx.eval("__type('salary', '5000000')")
    ctx.eval("__set('companySize', 'large')")
    ctx.eval("__set('industry', '35.6')")
    ctx.eval("__calc()")
    verify("calcBtn", 5000000, "large", 35.6, "5,000,000")
    ctx.eval("__reset()")
    s = state()
    check("reset/salary", s["__salary"] == "3,000,000", s["__salary"])
    check("reset/company", s["__companySize"] == "under150", s["__companySize"])
    check("reset/industry", s["__industry"] == "8.6", s["__industry"])
    check("reset/injRate", s["__injRate"] == "", s["__injRate"])
    check("reset/total", s["resEmpTotal"] == "299,840원", s["resEmpTotal"])
    check("reset/26Total", s["res26Total"] == "291,520원", s["res26Total"])
    check("reset/diff", s["resDiffMonth"] == "+8,320원" and s["resDiffYear"] == "+99,840원",
          s["resDiffMonth"] + " " + s["resDiffYear"])
    check("reset/emprTotal", s["resEmprTotal"] == "333,140원", s["resEmprTotal"])
    check("reset/cost", s["resTotalCost"] == "3,333,140원", s["resTotalCost"])
    check("reset/26Nps", s["res26Nps"] == "142,500원" and s["res27Nps"] == "150,000원", s["res26Nps"])
    check("reset/26Ltci", s["res26Ltci"] == "14,170원" and s["res27Ltci"] == "14,990원", s["res26Ltci"])
    check("reset/noteStart", s["resNote"].startswith("기준소득월액 3,000,000원(상한 659만·하한 41만 적용) · 고용안정 0.25% · 산재 8.6‰"), s["resNote"])
    check("reset/noteTail", "고용보험 실업급여 2.0% 개정안이 시행되면 근로자·사업주 각 0.1%p(월 보수 3,000,000원 기준 각 3,000원)가 추가됩니다." in s["resNote"], s["resNote"])

    # 8) hand-calculated spot checks (300만원, 150명 미만, 8.6‰)
    ctx.eval("__reset()")
    s = state()
    check("hand/emp", [s["resNpsEmp"], s["resHealthEmp"], s["resLtciEmp"], s["resEiEmp"]] ==
          ["150,000원", "107,850원", "14,990원", "27,000원"], str([s["resNpsEmp"], s["resHealthEmp"], s["resLtciEmp"], s["resEiEmp"]]))
    check("hand/empr", [s["resNpsEmpr"], s["resHealthEmpr"], s["resLtciEmpr"], s["resEiEmpr"], s["resInjEmpr"]] ==
          ["150,000원", "107,850원", "14,990원", "34,500원", "25,800원"],
          str([s["resNpsEmpr"], s["resHealthEmpr"], s["resLtciEmpr"], s["resEiEmpr"], s["resInjEmpr"]]))

    # 9) static content checks in HTML (key facts & phrases)
    for phrase in [
        "국민연금법 제88조", "법률 제20903호", "건강보험정책심의위원회", "0.9994%", "13.90%", "13.14%",
        "고용산재보험료징수법 시행령 제12조", "2026.12.18", "6,590,000원", "410,000원", "보건복지부고시 제2026-31호",
        "2026.12.24", "고용보험 실업급여 2.0%", "+8,320원", "연 +99,840원", "2027년 1월분",
        "david7645.github.io/tax-calculator-kr/tools/social-insurance-2027/", "연말정산 절세 계산기", "연봉 실수령액 계산기",
    ]:
        check(f"html[{phrase}]", phrase in html, "missing")

    print(f"\npassed {passed}, failed {len(failures)}")
    for f in failures[:80]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
