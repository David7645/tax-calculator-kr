#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/gift-tax-2027/index.html 인라인 JS 를 quickjs 로 실행해 2027년 증여세 계산을 검증한다 (2027-01-01).

기준: 상속세 및 증여세법(법률 제22150호, 2027.1.1. 시행) 제53조(증여재산공제: 배우자 6억, 직계존속 5천만·미성년 2천만,
직계비속 5천만, 기타친족 1천만), 제53조의2(혼인·출산 공제 1억, 평생 합산), 제47조(10년 내 동일인 증여 과세가액 1천만원
이상 합산), 제55조(과세최저한 50만원), 제56조·제26조(세율 10~50%), 제57조(세대생략 할증 30%, 미성년 20억 초과 40%),
제58조(기납부세액 공제), 제69조(신고세액공제 3%).
"""
import json
import random
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/gift-tax-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
assert len(scripts) == 1, f"expected 1 inline script, got {len(scripts)}"
code = scripts[0]

IN_IDS = ["giftAmt", "debtAmt", "relation", "minor", "priorDeduction", "priorGift",
          "marriageDeduction", "genSkip", "priorTax", "filed"]
BTN_IDS = ["calcBtn", "resetBtn", "ex1Btn", "ex2Btn", "ex3Btn"]
RES_IDS = ["resGross", "resDeductionBase", "resDeductionMarriage", "resTaxBase", "resRate",
           "resGrossTax", "resSurcharge", "resPriorTax", "resFilingCredit", "resFinal",
           "resNote", "resWarn"]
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
  __els.giftAmt.value = String(o.giftAmt);
  __els.debtAmt.value = String(o.debtAmt);
  __els.relation.value = o.relation;
  __els.minor.checked = !!o.minor;
  __els.priorDeduction.value = String(o.priorDeduction);
  __els.priorGift.value = String(o.priorGift);
  __els.marriageDeduction.value = String(o.marriageDeduction);
  __els.genSkip.checked = !!o.genSkip;
  __els.priorTax.value = String(o.priorTax);
  __els.filed.checked = !!o.filed;
  __fire('calcBtn', 'click');
  return __state();
}
function __btn(id){ __fire(id, 'click'); return __state(); }
function __vals(){ return JSON.stringify({ giftAmt: __els.giftAmt.value, relation: __els.relation.value,
  minor: __els.minor.checked, filed: __els.filed.checked }); }
"""

KEYS = ["giftAmt", "debtAmt", "relation", "minor", "priorDeduction", "priorGift",
        "marriageDeduction", "genSkip", "priorTax", "filed"]

# ---------------- independent reference model ----------------
BRACKETS = [(100_000_000, 0.10, 0), (500_000_000, 0.20, 10_000_000),
            (1_000_000_000, 0.30, 60_000_000), (3_000_000_000, 0.40, 160_000_000),
            (None, 0.50, 460_000_000)]
LIMITS = {"spouse": 600_000_000, "desc": 50_000_000, "other": 10_000_000, "third": 0}


def won(n):
    return f"{int(n):,}원"


def num(v):
    digits = re.sub(r"[^0-9]", "", str(v))
    return int(digits) if digits else 0


def ref(o):
    gift = num(o["giftAmt"])
    debt = num(o["debtAmt"])
    rel = o["relation"]
    minor = bool(o["minor"])
    prior_ded = max(0, int(o["priorDeduction"]))
    prior_gift = max(0, int(o["priorGift"]))
    marriage = max(0, int(o["marriageDeduction"]))
    gen = bool(o["genSkip"])
    prior_tax = max(0, int(o["priorTax"]))
    filed = bool(o["filed"])

    gross = max(0, gift - debt) + (prior_gift if prior_gift >= 10_000_000 else 0)
    if rel == "asc":
        limit = 20_000_000 if minor else 50_000_000
    else:
        limit = LIMITS[rel]
    base_ded = min(gross, max(0, limit - prior_ded))
    marriage_ded = min(gross - base_ded, min(marriage, 100_000_000)) if rel == "asc" else 0
    tax_base = max(0, gross - base_ded - marriage_ded)

    out = {}
    if tax_base < 500_000:
        out.update(resGross=won(gross), resDeductionBase=won(base_ded),
                   resDeductionMarriage=won(marriage_ded), resTaxBase=won(tax_base),
                   resRate="과세최저한 적용 (0원)", resGrossTax=won(0), resSurcharge=won(0),
                   resPriorTax=won(0), resFilingCredit=won(0), resFinal=won(0),
                   resNote="과세표준 50만원 미만은 증여세를 부과하지 않습니다")
        return out

    for cap, rate, ded in BRACKETS:
        if cap is None or tax_base <= cap:
            break
    gross_tax = int(tax_base * rate - ded) if (tax_base * rate - ded) >= 0 else 0
    # JS Math.floor on float; all values are integers here so int() equals floor
    sur_rate = 0.40 if (minor and gross > 2_000_000_000) else 0.30
    surcharge = int(gross_tax * sur_rate) if gen else 0
    total = gross_tax + surcharge
    prior_ded_tax = min(prior_tax, total)
    filing = int((total - prior_ded_tax) * 0.03) if filed else 0
    final = max(0, total - prior_ded_tax - filing)
    out.update(resGross=won(gross), resDeductionBase=won(base_ded),
               resDeductionMarriage=won(marriage_ded), resTaxBase=won(tax_base),
               resGrossTax=won(gross_tax), resSurcharge=won(surcharge),
               resPriorTax=won(prior_ded_tax), resFilingCredit=won(filing), resFinal=won(final))
    return out


def main():
    pre = "var __IDS__=" + json.dumps(IDS) + "; var __RES_IDS__=" + json.dumps(RES_IDS) + ";" + PRELUDE
    ctx = quickjs.Context()
    ctx.eval(pre + code + BOOT)
    ctx.eval("var __last = __set({giftAmt:100000000,debtAmt:0,relation:'asc',minor:false,priorDeduction:0,priorGift:0,marriageDeduction:0,genSkip:false,priorTax:0,filed:true});")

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

    base = dict(giftAmt=100_000_000, debtAmt=0, relation="asc", minor=False, priorDeduction=0,
                priorGift=0, marriageDeduction=0, genSkip=False, priorTax=0, filed=True)

    # 1) 예시 버튼 3개 + 초기화
    for btn, exp_final in [("ex1Btn", "4,850,000원"), ("ex2Btn", "0원"), ("ex3Btn", "100,880,000원")]:
        js = json.loads(ctx.eval(f"__btn('{btn}')"))
        if js["resFinal"] == exp_final:
            passed += 1
        else:
            failed.append((btn, "resFinal", exp_final, js["resFinal"], None))
    js = json.loads(ctx.eval("__btn('resetBtn')"))
    if js["resFinal"] == "4,850,000원":
        passed += 1
    else:
        failed.append(("resetBtn", "resFinal", "4,850,000원", js["resFinal"], None))

    # 2) 고정 경계 케이스
    cases = [
        dict(base, relation="spouse", giftAmt=600_000_000),                              # 배우자 공제 소진
        dict(base, relation="spouse", giftAmt=1_000_000_000),                             # 과표 4억 → 20% - 1천만
        dict(base, relation="asc", giftAmt=50_000_000),                                   # 공제 한도 정확히
        dict(base, relation="asc", giftAmt=50_499_999),                                   # 과표 499,999 과세최저한
        dict(base, relation="asc", giftAmt=50_500_000),                                   # 과표 500,000 과세
        dict(base, relation="asc", minor=True, giftAmt=70_000_000),                       # 미성년 2천만
        dict(base, relation="desc", giftAmt=50_000_000),                                  # 직계비속
        dict(base, relation="other", giftAmt=60_000_000),                                 # 기타친족 1천만
        dict(base, relation="third", giftAmt=100_000_000),                                # 공제 없음
        dict(base, relation="asc", giftAmt=130_000_000, debtAmt=30_000_000),              # 채무 차감
        dict(base, relation="asc", giftAmt=30_000_000, debtAmt=100_000_000),              # 채무 > 증여
        dict(base, relation="asc", priorGift=9_999_999, giftAmt=100_000_000),             # 합산 미적용
        dict(base, relation="asc", priorGift=10_000_000, giftAmt=100_000_000),            # 합산 적용
        dict(base, relation="asc", priorDeduction=30_000_000, giftAmt=100_000_000),       # 공제 잔여 2천만
        dict(base, relation="asc", priorDeduction=80_000_000, giftAmt=100_000_000),       # 공제 소진
        dict(base, relation="asc", marriageDeduction=50_000_000, giftAmt=100_000_000),    # 혼인공제 일부
        dict(base, relation="asc", marriageDeduction=150_000_000, giftAmt=200_000_000),   # 혼인공제 1억 상한
        dict(base, relation="desc", marriageDeduction=50_000_000, giftAmt=200_000_000),   # 직계존속 외 0
        dict(base, relation="desc", genSkip=True, giftAmt=2_000_000_000, minor=False),    # 할증 30%
        dict(base, relation="desc", genSkip=True, minor=True, giftAmt=1_500_000_000),     # 미성년 15억 → 30%
        dict(base, relation="desc", genSkip=True, minor=True, giftAmt=2_100_000_000),     # 미성년 21억 → 40%
        dict(base, relation="desc", genSkip=False, minor=True, giftAmt=2_100_000_000),    # 할증 없음
        dict(base, giftAmt=100_000_000, priorTax=3_000_000),                              # 기납부세액
        dict(base, giftAmt=100_000_000, priorTax=99_000_000),                             # 기납부세액 상한
        dict(base, giftAmt=100_000_000, filed=False),                                     # 미신고
        dict(base, giftAmt=500_000_000, relation="asc"),                                  # 과표 4.5억
        dict(base, giftAmt=1_000_050_000, relation="asc"),                                # 과표 9.5억 → 30%
        dict(base, giftAmt=3_000_050_000, relation="asc"),                                # 과표 29.5억 → 40%
        dict(base, giftAmt=3_100_000_000, relation="asc"),                                # 과표 30.5억 → 50%
        dict(base, giftAmt="100,000,000"),                                                # 콤마 문자열
        dict(base, giftAmt="1억"),                                                        # 숫자 외 문자 → 1
        dict(base, giftAmt=0),
    ]
    for i, c in enumerate(cases):
        check(c, f"case{i}")

    # 3) 랜덤 케이스 1,500건
    rnd = random.Random(20270101)
    rels = ["spouse", "asc", "desc", "other", "third"]
    for i in range(1500):
        o = dict(base)
        o["relation"] = rnd.choice(rels)
        o["minor"] = rnd.random() < 0.3
        mag = rnd.choice([10**6, 10**7, 10**8, 10**9])
        o["giftAmt"] = rnd.randint(0, mag * rnd.choice([1, 3, 10])) // 1000 * 1000
        o["debtAmt"] = rnd.choice([0, 0, 0, rnd.randint(0, o["giftAmt"])])
        o["priorDeduction"] = rnd.choice([0, 0, rnd.choice([10**7, 5 * 10**7, 10**8, 6 * 10**8])])
        o["priorGift"] = rnd.choice([0, 0, 9_999_999, 10_000_000, rnd.randint(0, 3 * 10**8)])
        o["marriageDeduction"] = rnd.choice([0, 0, 0, 10**8, rnd.randint(0, 2 * 10**8)])
        o["genSkip"] = rnd.random() < 0.4
        o["priorTax"] = rnd.choice([0, 0, rnd.randint(0, 6 * 10**8)])
        o["filed"] = rnd.random() < 0.8
        check(o, f"rand{i}")

    print(f"passed {passed}/{passed + len(failed)}")
    if failed:
        for f in failed[:10]:
            print("FAIL", f)
        sys.exit(1)


if __name__ == "__main__":
    main()
