#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/edu-tax-credit-2027/index.html 인라인 JS 를 quickjs 로 실행해 2026년 귀속 교육비 세액공제 계산을 검증한다 (2026-12-31).

기준: 소득세법 제59조의4 제3항(교육비 세액공제 — 공제율 15%, 본인 한도 없음, 취학 전·초중고 1명당 연 300만원,
대학생 1명당 연 900만원, 장애인 특수교육비 한도 없음, 9세 미만·2학년 이하 초등학생 예능·체육 학원비 포함),
시행령 제118조의6(교육비 범위·교복 50만·현장체험 30만·예능 학원·체육시설),
지방소득세 = 소득세의 10%.
"""
import json
import random
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/edu-tax-credit-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IN_IDS = ["selfEdu", "disabledEdu", "preCount", "prePer", "preFine",
          "schoolCount", "schoolPer", "schoolArts", "uniCount", "uniPer"]
BTN_IDS = ["calcBtn", "resetBtn", "ex1Btn", "ex2Btn", "ex3Btn"]
RES_IDS = ["resTotalSave", "resSelfIn", "resPreIn", "resSchoolIn", "resUniIn", "resDisabledIn",
           "resSelf", "resPre", "resSchool", "resUni", "resDisabled",
           "resTotal", "resCredit", "resLocal", "resTotalSave2", "resOver", "resStd", "resWarn", "resNote"]
IDS = IN_IDS + BTN_IDS + RES_IDS

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', textContent:'', disabled:false, style:{}, handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
__IN_IDS__.forEach(function(id){ __els[id].value = "0"; });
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
  return JSON.stringify(o);
}
function __set(o){
  __IN_IDS__.forEach(function(id){ __els[id].value = String(o[id]); });
  __fire('calcBtn', 'click');
}
function __btn(id){ __fire(id, 'click'); }
function __vals(){
  var o = {};
  __IN_IDS__.forEach(function(id){ o[id] = __els[id].value; });
  return JSON.stringify(o);
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE.replace("__IDS__", json.dumps(IDS)).replace("__IN_IDS__", json.dumps(IN_IDS)))
ctx.eval(code)
ctx.eval(BOOT.replace("__RES_IDS__", json.dumps(RES_IDS)).replace("__IN_IDS__", json.dumps(IN_IDS)))


def fmt(n):
    return "{:,}".format(int(n))


def won(n):
    return fmt(n) + "원"


def int_amt(v):
    s = re.sub(r"[^0-9.\-]", "", str(v))
    try:
        f = float(s) if s else 0.0
    except ValueError:
        f = 0.0
    return max(0, int(f)) if f == f else 0


def cnt(v):
    return max(0, int_amt(v))


def model(o):
    self_edu = int_amt(o["selfEdu"])
    disabled = int_amt(o["disabledEdu"])
    pre_count = cnt(o["preCount"])
    pre_per = int_amt(o["prePer"])
    pre_fine = int_amt(o["preFine"])
    school_count = cnt(o["schoolCount"])
    school_per = int_amt(o["schoolPer"])
    school_arts = int_amt(o["schoolArts"])
    uni_count = cnt(o["uniCount"])
    uni_per = int_amt(o["uniPer"])

    warn = []
    if pre_fine > pre_per:
        warn.append("취학 전 학원·체육시설 수강료가 1인당 교육비 총액보다 큽니다. 다시 확인해 주세요.")
    if school_arts > school_per:
        warn.append("초등 저학년 예능·체육 학원비가 1인당 교육비 총액보다 큽니다. 다시 확인해 주세요.")
    if pre_count > 0 and pre_per == 0:
        warn.append("취학 전 아동 수를 입력했으면 1인당 연간 교육비를 입력해 주세요.")
    if school_count > 0 and school_per == 0:
        warn.append("초·중·고 자녀 수를 입력했으면 1인당 연간 교육비를 입력해 주세요.")
    if uni_count > 0 and uni_per == 0:
        warn.append("대학생 자녀 수를 입력했으면 1인당 연간 교육비를 입력해 주세요.")

    pre_el = min(pre_per, 3000000) * pre_count
    school_el = min(school_per, 3000000) * school_count
    uni_el = min(uni_per, 9000000) * uni_count
    total = self_edu + disabled + pre_el + school_el + uni_el
    credit = total * 15 // 100
    local = credit * 10 // 100
    total_save = credit + local

    over = []
    if pre_per > 3000000 and pre_count > 0:
        over.append("취학 전 아동: 1인당 " + won(pre_per) + " 중 " + won(3000000) + "까지만 공제(초과 " + won(pre_per - 3000000) + ").")
    if school_per > 3000000 and school_count > 0:
        over.append("초·중·고: 1인당 " + won(school_per) + " 중 " + won(3000000) + "까지만 공제(초과 " + won(school_per - 3000000) + ").")
    if uni_per > 9000000 and uni_count > 0:
        over.append("대학생: 1인당 " + won(uni_per) + " 중 " + won(9000000) + "까지만 공제(초과 " + won(uni_per - 9000000) + ").")
    over_text = ("한도 초과로 공제 대상에서 빠진 금액이 있습니다. " + " ".join(over)) if over else ""

    if total > 0 and credit < 130000:
        std = "교육비 세액공제액 " + won(credit) + "이 표준세액공제 130,000원보다 작습니다. 다른 특별세액공제가 없다면 표준세액공제를 받는 편이 유리합니다."
    elif total > 0:
        std = "교육비 세액공제액 " + won(credit) + "이 표준세액공제 130,000원보다 커서 교육비 세액공제가 유리합니다. 다만 교육비 공제를 받으면 표준세액공제는 받을 수 없습니다."
    else:
        std = ""

    note = ("2026년 귀속 연말정산 기준(소득세법 제59조의4 제3항, 시행령 제118조의6)입니다. "
            "공제율 15%·지방소득세 10%를 단순 적용한 추정치이며, 산출세액 한도와 다른 공제는 반영하지 않았습니다.")

    return {
        "resWarn": " ".join(warn),
        "resSelfIn": won(self_edu), "resPreIn": won(pre_per * pre_count),
        "resSchoolIn": won(school_per * school_count), "resUniIn": won(uni_per * uni_count),
        "resDisabledIn": won(disabled),
        "resSelf": won(self_edu), "resPre": won(pre_el), "resSchool": won(school_el),
        "resUni": won(uni_el), "resDisabled": won(disabled),
        "resTotal": won(total), "resCredit": won(credit), "resLocal": won(local),
        "resTotalSave": won(total_save), "resTotalSave2": won(total_save),
        "resOver": over_text, "resStd": std, "resNote": note,
    }


passed = 0
failed = 0
failures = []


def run_js(o):
    ctx.eval("__set(%s)" % json.dumps(o))
    return json.loads(ctx.eval("__state()"))


def diff_of(got, exp):
    return {k: (got.get(k), exp.get(k)) for k in RES_IDS if got.get(k) != exp.get(k)}


def check(name, o, expect=None):
    global passed, failed
    got = run_js(o)
    exp = expect if expect is not None else model(o)
    d = diff_of(got, exp)
    if not d:
        passed += 1
    else:
        failed += 1
        if len(failures) < 40:
            failures.append((name, o, d))


def blank():
    return {k: "0" for k in IN_IDS}


def main():
    global passed, failed

    # 0) 초기 로드 = 전부 0
    st = json.loads(ctx.eval("__state()"))
    d = diff_of(st, model(blank()))
    if not d:
        passed += 1
    else:
        failed += 1
        failures.append(("initial", {}, d))

    # 1) 예시 버튼
    for btn, exp in [
        ("ex1Btn", {"preCount": "1", "prePer": "4,200,000"}),
        ("ex2Btn", {"uniCount": "1", "uniPer": "11,000,000"}),
        ("ex3Btn", {"schoolCount": "1", "schoolPer": "2,280,000", "schoolArts": "1,800,000"}),
    ]:
        ctx.eval("__btn('%s')" % btn)
        st = json.loads(ctx.eval("__state()"))
        vals = json.loads(ctx.eval("__vals()"))
        o = blank(); o.update(exp)
        d = diff_of(st, model(o))
        if not d and vals == o:
            passed += 1
        else:
            failed += 1
            failures.append((btn, vals, d))
    ctx.eval("__btn('resetBtn')")
    st = json.loads(ctx.eval("__state()"))
    d = diff_of(st, model(blank()))
    if not d:
        passed += 1
    else:
        failed += 1
        failures.append(("resetBtn", {}, d))

    # 2) 대표 케이스 (본문 예시 검산 포함)
    cases = [
        # 예시 1: 취학 전 1명 420만 → 300만 한도 → 45만/4.5만
        {"preCount": "1", "prePer": "4,200,000"},
        # 예시 2: 대학생 1명 1,100만 → 900만 한도 → 135만/13.5만
        {"uniCount": "1", "uniPer": "11,000,000"},
        # 예시 3: 초2 태권도 180만 + 방과후 48만 = 228만 → 34.2만/3.42만
        {"schoolCount": "1", "schoolPer": "2,280,000", "schoolArts": "1,800,000"},
        # 본인 대학원 600만 + 직업훈련 30만
        {"selfEdu": "6,300,000"},
        # 장애인 특수교육비 500만
        {"disabledEdu": "5,000,000"},
        # 복합: 취학 전 2명(각 350만·100만), 초중고 2명(각 300만·150만), 대학생 1명(950만)
        {"preCount": "2", "prePer": "3,500,000", "schoolCount": "2", "schoolPer": "1,500,000",
         "uniCount": "1", "uniPer": "9,500,000", "selfEdu": "1,000,000"},
        # 한도 정확히 걸침
        {"preCount": "1", "prePer": "3,000,000", "schoolCount": "1", "schoolPer": "3,000,000",
         "uniCount": "1", "uniPer": "9,000,000"},
        # 한도 초과
        {"preCount": "1", "prePer": "3,000,001", "schoolCount": "3", "schoolPer": "4,000,000",
         "uniCount": "2", "uniPer": "10,000,000"},
        # 표준세액공제 비교: 50만원 교육비 → 7.5만 < 13만
        {"preCount": "1", "prePer": "500,000"},
        # 표준세액공제 경계: 866,666 → 129,999 / 866,667 → 130,000
        {"selfEdu": "866,666"},
        {"selfEdu": "866,667"},
        # 경고: 수강료 > 교육비
        {"preCount": "1", "prePer": "1,000,000", "preFine": "2,000,000"},
        {"schoolCount": "1", "schoolPer": "1,000,000", "schoolArts": "2,000,000"},
        # 경고: 인원만 입력
        {"preCount": "1", "schoolCount": "2", "uniCount": "1"},
        # 금액 0원 + 인원 0
        {"preCount": "0", "prePer": "3,000,000"},
        # 큰 금액
        {"selfEdu": "80,000,000", "disabledEdu": "20,000,000", "preCount": "3", "prePer": "5,000,000",
         "schoolCount": "3", "schoolPer": "4,000,000", "uniCount": "3", "uniPer": "12,000,000"},
    ]
    for i, c in enumerate(cases):
        o = blank(); o.update(c)
        check("case-%d" % i, o)

    # 3) 무작위 1,500건
    rnd = random.Random(20261231)
    amounts = [0, 100000, 300000, 500000, 866666, 866667, 1000000, 1500000, 2280000, 3000000, 3000001,
               4200000, 5000000, 9000000, 9000001, 11000000, 15000000, 20000000]
    for i in range(1500):
        o = {}
        o["selfEdu"] = "{:,}".format(rnd.choice([0, 0, 300000, 1000000, 3000000, 6300000, 12000000]))
        o["disabledEdu"] = "{:,}".format(rnd.choice([0, 0, 0, 1000000, 5000000]))
        o["preCount"] = str(rnd.choice([0, 0, 1, 1, 2, 3]))
        o["prePer"] = "{:,}".format(rnd.choice(amounts))
        o["preFine"] = "{:,}".format(rnd.choice([0, 0, 1000000, 2000000]))
        o["schoolCount"] = str(rnd.choice([0, 0, 1, 1, 2, 3]))
        o["schoolPer"] = "{:,}".format(rnd.choice(amounts))
        o["schoolArts"] = "{:,}".format(rnd.choice([0, 0, 1800000, 3000000]))
        o["uniCount"] = str(rnd.choice([0, 0, 1, 1, 2]))
        o["uniPer"] = "{:,}".format(rnd.choice(amounts))
        check("random-%d" % i, o)

    # 4) 반올림·정수 오차 검증: 15%·10%가 정확히 떨어지는 금액들 (float 곱셈 오차 방지)
    for amt in [6000000, 9000000, 3000000, 600000, 1200000, 900000, 20000000, 9000000 * 3]:
        check("int-exact-%d" % amt, dict(blank(), selfEdu="{:,}".format(amt)))
        exp = model(dict(blank(), selfEdu="{:,}".format(amt)))
        if amt * 15 % 100 == 0 and exp["resCredit"] != won(amt * 15 // 100):
            failed += 1
            failures.append(("exact-model-%d" % amt, {}, {"resCredit": (exp["resCredit"], won(amt * 15 // 100))}))

    print("passed %d / %d, failed %d" % (passed, passed + failed, failed))
    for f in failures[:15]:
        print("FAIL", f[0], f[1])
        print("   ", str(f[2])[:1200])
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
