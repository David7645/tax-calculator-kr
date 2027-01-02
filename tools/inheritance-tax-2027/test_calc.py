#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/inheritance-tax-2027/index.html 인라인 JS 를 quickjs 로 실행해 2027년 상속세 계산을 검증한다 (2027-01-02).

기준: 상속세 및 증여세법(법률 제22150호, 2027.1.1. 시행)
제18조(기초공제 2억), 제19조(배우자 상속공제: 한도금액=(A-B+C)×D-E, 30억 한도, 실제 5억 미만이면 5억),
제20조(자녀 5천만·미성년 1천만×19세까지 연수·65세 이상 5천만), 제21조(일괄공제 5억, 배우자 단독상속 제외),
제22조(금융재산 상속공제 20%·2천만~최대 2억), 제24조(공제 적용 한도), 제26조(세율 10~50%),
제27조(세대생략 할증 30%, 미성년 20억 초과 40%), 제69조(신고세액공제 3%).
"""
import json
import random
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/inheritance-tax-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
assert len(scripts) == 1, f"expected 1 inline script, got {len(scripts)}"
code = scripts[0]

IN_IDS = ["estateAmt", "debtAmt", "priorGiftAmt", "hasSpouse", "spouseActual", "childrenCnt",
          "minorAges", "elderlyCnt", "financialAmt", "genSkip", "filed"]
BTN_IDS = ["calcBtn", "resetBtn", "ex1Btn", "ex2Btn", "ex3Btn"]
RES_IDS = ["resTaxableEstate", "resBasic", "resSpouse", "resFinancial", "resDeductTotal",
           "resTaxBase", "resRate", "resGrossTax", "resSurcharge", "resFilingCredit",
           "resFinal", "resNote", "resWarn"]
IDS = IN_IDS + BTN_IDS + RES_IDS

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', style:{}, handlers:{},
  addEventListener:function(e,f){ (this.handlers[e]=this.handlers[e]||[]).push(f); } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
var document = { getElementById: function(id){ return __els[id] || null; }, addEventListener: function(){} };
var window = {};
Number.prototype.toLocaleString = function(){
  var n = Number(this);
  var neg = n < 0; if (neg) n = -n;
  var s = String(Math.round(n));
  s = s.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + s;
};
"""

BOOT = r"""
function __fire(id, ev){
  var e = __els[id]; var hs = e.handlers[ev] || [];
  for (var i=0;i<hs.length;i++) hs[i].call(e, {});
}
function __state(){
  var o = {};
  __RES_IDS__.forEach(function(id){ o[id] = __els[id].textContent; });
  return JSON.stringify(o);
}
function __set(o){
  __els.estateAmt.value = String(o.estateAmt);
  __els.debtAmt.value = String(o.debtAmt);
  __els.priorGiftAmt.value = String(o.priorGiftAmt);
  __els.hasSpouse.checked = !!o.hasSpouse;
  __els.spouseActual.value = String(o.spouseActual);
  __els.childrenCnt.value = String(o.childrenCnt);
  __els.minorAges.value = String(o.minorAges);
  __els.elderlyCnt.value = String(o.elderlyCnt);
  __els.financialAmt.value = String(o.financialAmt);
  __els.genSkip.checked = !!o.genSkip;
  __els.filed.checked = !!o.filed;
  __fire('calcBtn', 'click');
  return __state();
}
function __btn(id){ __fire(id, 'click'); return __state(); }
"""

BRACKETS = [(100_000_000, 0.10, 0), (500_000_000, 0.20, 10_000_000),
            (1_000_000_000, 0.30, 60_000_000), (3_000_000_000, 0.40, 160_000_000),
            (None, 0.50, 460_000_000)]


def won(n):
    return f"{int(n):,}원"


def num(v):
    digits = re.sub(r"[^0-9]", "", str(v))
    return int(digits) if digits else 0


def valid_minor_ages(raw):
    ages = []
    over = False
    for t in re.split(r"[\s,]+", str(raw or "").strip()):
        if not t:
            continue
        if not re.fullmatch(r"-?\d+", t):
            continue
        a = int(t)
        if 0 <= a <= 18:
            ages.append(a)
        elif a >= 19:
            over = True
    return ages, over


def ref(o):
    estate = num(o["estateAmt"])
    debt = num(o["debtAmt"])
    prior_gift = num(o["priorGiftAmt"])
    has_spouse = bool(o["hasSpouse"])
    spouse_actual = num(o["spouseActual"])
    children = min(20, max(0, num(o["childrenCnt"])))
    ages, over18 = valid_minor_ages(o["minorAges"])
    elderly = num(o["elderlyCnt"])
    financial = num(o["financialAmt"])
    gen_skip = bool(o["genSkip"])
    filed = bool(o["filed"])

    net_estate = max(0, estate - debt)
    taxable_estate = net_estate + prior_gift

    minor_ded = sum((19 - a) * 10_000_000 for a in ages)
    child_ded = 50_000_000 * children
    elderly_ded = 50_000_000 * elderly
    basic_ded = 200_000_000 + child_ded + minor_ded + elderly_ded

    spouse_only = has_spouse and children == 0
    basic_applied = basic_ded if spouse_only else max(basic_ded, 500_000_000)

    spouse_ded = 0
    if has_spouse:
        share = 1.5 / (children + 1.5) if children > 0 else 1
        limit = min(int((net_estate + prior_gift) * share), 3_000_000_000)
        spouse_ded = min(max(spouse_actual, 500_000_000), limit, 3_000_000_000)

    fin_ded = 0
    if financial > 0:
        fin_ded = max(int(financial * 0.2), 20_000_000) if financial > 20_000_000 else financial
        fin_ded = min(fin_ded, 200_000_000)

    deduct_raw = basic_applied + spouse_ded + fin_ded
    deduct_cap = taxable_estate - (prior_gift if taxable_estate > 500_000_000 else 0)
    deduct_total = max(0, min(deduct_raw, deduct_cap))
    tax_base = max(0, taxable_estate - deduct_total)

    out = dict(resTaxableEstate=won(taxable_estate), resBasic=won(basic_applied),
               resSpouse=won(spouse_ded), resFinancial=won(fin_ded),
               resDeductTotal=won(deduct_total), resTaxBase=won(tax_base))
    if tax_base == 0:
        out.update(resRate="-", resGrossTax=won(0), resSurcharge=won(0),
                   resFilingCredit=won(0), resFinal=won(0))
        return out

    for cap, rate, ded in BRACKETS:
        if cap is None or tax_base <= cap:
            break
    gross_tax = max(0, int(tax_base * rate - ded))
    surcharge = 0
    if gen_skip:
        sr = 0.40 if (len(ages) >= 1 and taxable_estate > 2_000_000_000) else 0.30
        surcharge = int(gross_tax * sr)
    total = gross_tax + surcharge
    filing = int(total * 0.03) if filed else 0
    final = max(0, total - filing)
    out.update(resRate=f"{int(rate * 100)}% · 누진공제 {ded:,}원", resGrossTax=won(gross_tax),
               resSurcharge=won(surcharge), resFilingCredit=won(filing), resFinal=won(final))
    return out


def main():
    pre = "var __IDS__=" + json.dumps(IDS) + "; var __RES_IDS__=" + json.dumps(RES_IDS) + ";" + PRELUDE
    ctx = quickjs.Context()
    ctx.eval(pre + code + BOOT)
    ctx.eval("var __last = __set({estateAmt:1000000000,debtAmt:0,priorGiftAmt:0,hasSpouse:true,"
             "spouseActual:0,childrenCnt:2,minorAges:'',elderlyCnt:0,financialAmt:0,genSkip:false,filed:true});")

    passed = 0
    failed = []

    def check(o, label):
        nonlocal passed
        js = json.loads(ctx.eval("__set(" + json.dumps(o) + ")"))
        exp = ref(o)
        for k, v in exp.items():
            got = js[k]
            if got != v:
                failed.append((label, k, v, got, o))
                return
        passed += 1

    base = dict(estateAmt=1_000_000_000, debtAmt=0, priorGiftAmt=0, hasSpouse=True, spouseActual=0,
                childrenCnt=2, minorAges="", elderlyCnt=0, financialAmt=0, genSkip=False, filed=True)

    # 1) 예시 버튼 3개 + 초기화 — 예시 적용 후 ref 와 일치하는지
    ex_states = {
        "ex1Btn": dict(base),
        "ex2Btn": dict(base, estateAmt=3_000_000_000, debtAmt=500_000_000, spouseActual=1_500_000_000,
                       minorAges="5, 9", financialAmt=300_000_000),
        "ex3Btn": dict(base, estateAmt=6_000_000_000, spouseActual=2_000_000_000, childrenCnt=1,
                       elderlyCnt=1, genSkip=True),
    }
    for btn, st in ex_states.items():
        js = json.loads(ctx.eval(f"__btn('{btn}')"))
        exp = ref(st)
        if all(js[k] == v for k, v in exp.items()):
            passed += 1
        else:
            failed.append((btn, "state", exp, {k: js[k] for k in exp}, st))
    js = json.loads(ctx.eval("__btn('resetBtn')"))
    exp = ref(base)
    if all(js[k] == v for k, v in exp.items()):
        passed += 1
    else:
        failed.append(("resetBtn", "state", exp, js, None))

    # 2) 고정 경계 케이스
    cases = [
        dict(base),                                                                   # 예시1: 10억, 배우자+자녀2
        dict(base, estateAmt=500_000_000),                                            # 5억 → 과세표준 0
        dict(base, estateAmt=600_000_000),                                            # 소액
        dict(base, hasSpouse=False, childrenCnt=1),                                   # 배우자 없음
        dict(base, hasSpouse=False, childrenCnt=1, spouseActual=100_000_000),         # 배우자 없는데 입력
        dict(base, childrenCnt=0),                                                    # 배우자 단독상속 → 일괄공제 불가
        dict(base, childrenCnt=0, minorAges="5"),                                     # 단독상속 + 미성년(모순 입력)
        dict(base, childrenCnt=3, elderlyCnt=1),                                      # 인적공제 > 5억
        dict(base, childrenCnt=2, minorAges="5, 9"),                                  # 인적공제 5.4억
        dict(base, childrenCnt=2, minorAges="0, 18"),                                 # 미성년 경계
        dict(base, childrenCnt=2, minorAges="19, 25"),                                # 19세 이상 제외
        dict(base, childrenCnt=2, minorAges="5, 5"),                                  # 중복 나이
        dict(base, childrenCnt=2, minorAges="abc, , 7"),                              # 잘못된 값 무시
        dict(base, estateAmt=10_000_000_000, spouseActual=5_000_000_000),             # 30억 한도
        dict(base, estateAmt=30_000_000_000, spouseActual=20_000_000_000, childrenCnt=1),  # 한도금액 30억
        dict(base, spouseActual=400_000_000),                                         # 5억 미만 → 5억(한도 내)
        dict(base, estateAmt=500_000_000, spouseActual=0),                            # 한도금액 < 5억
        dict(base, financialAmt=10_000_000),                                          # 2천만 이하 → 전액
        dict(base, financialAmt=20_000_000),                                          # 정확히 2천만
        dict(base, financialAmt=20_000_001),                                          # 20% vs 2천만
        dict(base, financialAmt=300_000_000),                                         # 20% = 6천만
        dict(base, financialAmt=2_000_000_000),                                       # 2억 상한
        dict(base, priorGiftAmt=200_000_000),                                         # 사전증여 가산
        dict(base, priorGiftAmt=200_000_000, estateAmt=400_000_000),                  # 과세가액 6억
        dict(base, priorGiftAmt=500_000_000, estateAmt=100_000_000),                  # 과세가액 6억, 제24조 한도
        dict(base, priorGiftAmt=200_000_000, estateAmt=3_000_000_000),                # 제24조 한도(과세가액 5억 초과)
        dict(base, debtAmt=1_500_000_000),                                            # 채무 > 재산
        dict(base, estateAmt=1_000_050_000),                                          # 30% 구간 진입
        dict(base, estateAmt=5_000_050_000),                                          # 40% 구간
        dict(base, estateAmt=30_000_050_000),                                         # 50% 구간
        dict(base, genSkip=True, estateAmt=1_000_000_000),                            # 할증 30%
        dict(base, genSkip=True, childrenCnt=1, estateAmt=6_000_000_000, spouseActual=2_000_000_000,
             elderlyCnt=1),                                                           # 예시3
        dict(base, genSkip=True, estateAmt=3_000_000_000, minorAges="5"),             # 미성년·과세가액 30억 → 40%
        dict(base, genSkip=True, estateAmt=2_000_000_000, minorAges="5"),             # 정확히 20억 → 30%
        dict(base, genSkip=False, minorAges="5", estateAmt=3_000_000_000),            # 할증 없음
        dict(base, filed=False),                                                      # 미신고
        dict(base, estateAmt="1,000,000,000"),                                        # 콤마 문자열
        dict(base, estateAmt="10억"),                                                 # 숫자 외 문자 → 10
        dict(base, estateAmt=0),
        dict(base, childrenCnt=99),                                                   # 20명 상한
    ]
    for i, c in enumerate(cases):
        check(c, f"case{i}")

    # 3) 랜덤 케이스 1,500건
    rnd = random.Random(20270102)
    for i in range(1500):
        o = dict(base)
        o["estateAmt"] = rnd.randint(0, rnd.choice([10**9, 3 * 10**9, 10 * 10**9, 40 * 10**9])) // 1000 * 1000
        o["debtAmt"] = rnd.choice([0, 0, 0, rnd.randint(0, o["estateAmt"] // 2)])
        o["priorGiftAmt"] = rnd.choice([0, 0, 0, rnd.randint(0, o["estateAmt"] // 2)])
        o["hasSpouse"] = rnd.random() < 0.8
        o["spouseActual"] = rnd.choice([0, 0, rnd.randint(0, o["estateAmt"] or 10**9)])
        o["childrenCnt"] = rnd.choice([0, 1, 1, 2, 2, 2, 3, 4])
        n_minor = rnd.choice([0, 0, 0, 1, 2])
        o["minorAges"] = ", ".join(str(rnd.randint(0, 18)) for _ in range(n_minor))
        o["elderlyCnt"] = rnd.choice([0, 0, 0, 1, 2])
        o["financialAmt"] = rnd.choice([0, 0, rnd.randint(0, 5 * 10**8)])
        o["genSkip"] = rnd.random() < 0.35
        o["filed"] = rnd.random() < 0.8
        check(o, f"rand{i}")

    print(f"passed {passed}/{passed + len(failed)}")
    if failed:
        for f in failed[:10]:
            print("FAIL", f)
        sys.exit(1)


if __name__ == "__main__":
    main()
