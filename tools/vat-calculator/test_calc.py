#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/vat-calculator/index.html 의 인라인 JS 를 quickjs 로 실행해 부가가치세 계산을 검증한다 (2026-12-21).

DOM 은 최소 스텁으로 대체하고, 입력값을 채운 뒤 이벤트 핸들러(input/change/click)를 호출한다.
기대값은 파이썬에서 같은 산식(부가가치세 10%, 10원 미만 버림, 간이과세 공급대가×부가가치율×10%)으로 독립 계산해 대조한다.
"""
import json
import math
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/vat-calculator/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["calcMode", "amount", "amountHint", "amountChips", "resSupply", "resVat", "resTotal", "resCalcNote",
       "bizType", "generalFields", "simpleFields", "generalResults", "simpleResults",
       "salesSupply", "purchaseSupply", "prepaid", "resSalesTax", "resPurchaseTax", "resPrepaid",
       "resPayableLabel", "resPayable", "generalTotalBox",
       "supplyTotal", "industry", "simplePurchase", "resSimpleBase", "resSimpleRate", "resSimpleVat", "resSimpleNote",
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
__els.calcMode.value = 'add';
__els.amount.value = '1,000,000';
__els.bizType.value = 'general';
__els.salesSupply.value = '30,000,000';
__els.purchaseSupply.value = '12,000,000';
__els.prepaid.value = '0';
__els.supplyTotal.value = '30,000,000';
__els.industry.value = '15';
__els.simplePurchase.value = '0';
__els.amountHint.textContent = '';
__els.generalFields.style.display = '';
__els.simpleFields.style.display = 'none';
__els.generalResults.style.display = '';
__els.simpleResults.style.display = 'none';
"""

HELPERS = r"""
function __fire(el, kind, ev){ if (el.handlers[kind]) el.handlers[kind].call(el, ev); }
function __set(id, val){
  var e = __els[id];
  e.value = String(val);
  if (e.handlers['change']) e.handlers['change'].call(e, {});
  else if (e.handlers['input']) e.handlers['input'].call(e, {});
}
function __type(id, raw){
  var e = __els[id];
  e.value = String(raw);
  if (e.handlers['input']) e.handlers['input'].call(e, {});
  else if (e.handlers['change']) e.handlers['change'].call(e, {});
}
function __calc(){ __els.calcBtn.handlers['click'].call(__els.calcBtn, {}); }
function __reset(){ __els.resetBtn.handlers['click'].call(__els.resetBtn, {}); }
function __chip(val){
  var el = __els.amountChips;
  el.handlers['click'].call(el, { target: { closest: function(){ return { getAttribute: function(){ return String(val); } }; } } });
}
function __state(){
  return JSON.stringify({
    supply: __els.resSupply.textContent, vat: __els.resVat.textContent, total: __els.resTotal.textContent,
    note: __els.resCalcNote.textContent, hint: __els.amountHint.textContent,
    salesTax: __els.resSalesTax.textContent, purchaseTax: __els.resPurchaseTax.textContent, prepaid: __els.resPrepaid.textContent,
    payableLabel: __els.resPayableLabel.textContent, payable: __els.resPayable.textContent,
    refundClass: __els.generalTotalBox.classList.contains('refund'),
    sBase: __els.resSimpleBase.textContent, sRate: __els.resSimpleRate.textContent,
    sVat: __els.resSimpleVat.textContent, sNote: __els.resSimpleNote.textContent,
    gFields: __els.generalFields.style.display, sFields: __els.simpleFields.style.display,
    gResults: __els.generalResults.style.display, sResults: __els.simpleResults.style.display,
    amount: __els.amount.value, salesSupply: __els.salesSupply.value, calcMode: __els.calcMode.value,
    bizType: __els.bizType.value, industry: __els.industry.value, supplyTotal: __els.supplyTotal.value
  });
}
"""


def floor10(x: float) -> int:
    return int(math.floor(x / 10.0) * 10)


def fmt_won(n: int) -> str:
    neg = n < 0
    n = abs(int(n))
    s = f"{n:,}"
    return ("-" if neg else "") + s + "원"


def ref_card1(mode: str, n: int):
    if mode == "add":
        vat = floor10(n * 10 / 100)
        supply = n
        total = n + vat
    elif mode == "inclusive":
        vat = floor10(n / 11)
        supply = n - vat
        total = n
    else:  # vatOnly
        vat = n
        supply = n * 10
        total = n * 11
    return fmt_won(supply), fmt_won(vat), fmt_won(total)


def ref_general(sales: int, purchase: int, prepaid: int):
    sales_tax = floor10(sales * 10 / 100)
    purchase_tax = floor10(purchase * 10 / 100)
    payable = sales_tax - purchase_tax - prepaid
    if payable < 0:
        label, amount, refund = "환급 예상", abs(payable), True
    else:
        label, amount, refund = "납부할 세액", payable, False
    return fmt_won(sales_tax), fmt_won(purchase_tax), fmt_won(prepaid), label, fmt_won(amount), refund


def ref_simple(total: int, rate: int, purchase: int):
    raw = floor10(total * rate / 100 * 10 / 100)
    vat = max(0, raw - purchase)
    if total < 48000000:
        note = "연간 공급대가 4,800만 원 미만: 납부의무가 면제됩니다(부가가치세법 제69조). 다만 신고는 해야 합니다."
    elif total < 104000000:
        note = "연간 공급대가 4,800만 원 이상 1억 400만 원 미만: 납부의무 대상이며 간이과세 기준(1억 400만 원 미만)에 해당합니다."
    else:
        note = "연간 공급대가 1억 400만 원 이상: 간이과세 기준(직전 연도 공급대가 1억 400만 원 미만)을 넘어 일반과세자로 전환될 수 있습니다(부가가치세법 제61조)."
    return fmt_won(total), f"부가가치율 {rate}%", fmt_won(vat), note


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
    check("load/supply", s["supply"] == "1,000,000원", s["supply"])
    check("load/vat", s["vat"] == "100,000원", s["vat"])
    check("load/total", s["total"] == "1,100,000원", s["total"])
    check("load/hint", s["hint"] == "공급가액을 입력하세요", s["hint"])
    check("load/salesTax", s["salesTax"] == "3,000,000원", s["salesTax"])
    check("load/purchaseTax", s["purchaseTax"] == "1,200,000원", s["purchaseTax"])
    check("load/payable", s["payable"] == "1,800,000원" and s["payableLabel"] == "납부할 세액", f"{s['payableLabel']} {s['payable']}")
    check("load/gFields", s["gFields"] == "block" and s["sFields"] == "none", f"{s['gFields']}/{s['sFields']}")
    check("load/simpleHidden", s["gResults"] == "block" and s["sResults"] == "none", f"{s['gResults']}/{s['sResults']}")
    check("load/simpleBase", s["sBase"] == "30,000,000원" and s["sRate"] == "부가가치율 15%", f"{s['sBase']} {s['sRate']}")
    check("load/simpleVat", s["sVat"] == "450,000원", s["sVat"])
    check("load/simpleNote", "4,800만 원 미만" in s["sNote"], s["sNote"])
    print("default:", s["supply"], s["vat"], s["total"], "|", s["payable"], "|", s["sVat"])

    # 2) card 1 cases
    card1_cases = [
        ("add", 1000000), ("add", 1234567), ("add", 5000000), ("add", 50000000), ("add", 99), ("add", 10),
        ("add", 100), ("add", 1234), ("add", 500500), ("add", 3333333),
        ("inclusive", 1100000), ("inclusive", 1000000), ("inclusive", 11000), ("inclusive", 12345),
        ("inclusive", 9999), ("inclusive", 5500000), ("inclusive", 33333333),
        ("vatOnly", 100000), ("vatOnly", 123450), ("vatOnly", 1), ("vatOnly", 90000), ("vatOnly", 333333),
    ]
    for mode, n in card1_cases:
        ctx.eval("__reset()")
        ctx.eval(f"__set('calcMode', '{mode}')")
        ctx.eval(f"__type('amount', '{n}')")
        s = state()
        es, ev, et = ref_card1(mode, n)
        check(f"c1/{mode}/{n}/supply", s["supply"] == es, f"got {s['supply']} want {es}")
        check(f"c1/{mode}/{n}/vat", s["vat"] == ev, f"got {s['vat']} want {ev}")
        check(f"c1/{mode}/{n}/total", s["total"] == et, f"got {s['total']} want {et}")
        check(f"c1/{mode}/{n}/amountFmt", s["amount"] == f"{n:,}", s["amount"])

    # 3) invalid / zero amount
    for raw in ["0", "", "abc", "---"]:
        ctx.eval("__reset()")
        ctx.eval(f"__type('amount', '{raw}')")
        s = state()
        check(f"c1/invalid/{raw!r}/zero", s["supply"] == "0원" and s["vat"] == "0원" and s["total"] == "0원",
              f"{s['supply']}/{s['vat']}/{s['total']}")
        check(f"c1/invalid/{raw!r}/note", s["note"] == "금액을 입력해 주세요.", s["note"])

    # 3b) typing strips non-digits and formats with commas
    ctx.eval("__reset()")
    ctx.eval("__type('amount', '12abc')")
    s = state()
    check("c1/strip/amount", s["amount"] == "12", s["amount"])
    check("c1/strip/value", s["supply"] == "12원" and s["vat"] == "0원" and s["total"] == "12원",
          f"{s['supply']}/{s['vat']}/{s['total']}")

    # 4) hints change with mode
    ctx.eval("__reset()")
    ctx.eval("__set('calcMode', 'inclusive')")
    check("hint/inclusive", state()["hint"] == "부가세가 포함된 합계 금액을 입력하세요", state()["hint"])
    ctx.eval("__set('calcMode', 'vatOnly')")
    check("hint/vatOnly", state()["hint"] == "부가가치세 금액을 입력하세요", state()["hint"])
    ctx.eval("__set('calcMode', 'add')")
    check("hint/add", state()["hint"] == "공급가액을 입력하세요", state()["hint"])

    # 5) chips
    ctx.eval("__reset()")
    ctx.eval("__chip(10000000)")
    s = state()
    check("chip/1000만/amount", s["amount"] == "10,000,000", s["amount"])
    check("chip/1000만/vat", s["vat"] == "1,000,000원" and s["total"] == "11,000,000원", f"{s['vat']}/{s['total']}")
    ctx.eval("__chip(50000000)")
    s = state()
    check("chip/5000만/total", s["total"] == "55,000,000원", s["total"])

    # 6) card 2 general cases
    gen_cases = [
        ("default", 30000000, 12000000, 0),
        ("prepaid_1m", 30000000, 12000000, 1000000),
        ("refund", 10000000, 20000000, 0),
        ("refund_with_prepaid", 10000000, 20000000, 500000),
        ("zero", 0, 0, 0),
        ("odd", 1234567, 234567, 0),
        ("exact_zero", 10000000, 10000000, 0),
        ("big", 1234567890, 987654321, 1234500),
        ("prepaid_over", 10000000, 1000000, 5000000),
    ]
    for name, sales, purchase, prep in gen_cases:
        ctx.eval("__reset()")
        ctx.eval(f"__type('salesSupply', '{sales}')")
        ctx.eval(f"__type('purchaseSupply', '{purchase}')")
        ctx.eval(f"__type('prepaid', '{prep}')")
        s = state()
        est, ept, epr, elb, ep, er = ref_general(sales, purchase, prep)
        check(f"gen/{name}/salesTax", s["salesTax"] == est, f"got {s['salesTax']} want {est}")
        check(f"gen/{name}/purchaseTax", s["purchaseTax"] == ept, f"got {s['purchaseTax']} want {ept}")
        check(f"gen/{name}/prepaid", s["prepaid"] == epr, f"got {s['prepaid']} want {epr}")
        check(f"gen/{name}/label", s["payableLabel"] == elb, f"got {s['payableLabel']} want {elb}")
        check(f"gen/{name}/payable", s["payable"] == ep, f"got {s['payable']} want {ep}")
        check(f"gen/{name}/refundClass", s["refundClass"] == er, f"got {s['refundClass']} want {er}")
        check(f"gen/{name}/commaFmt", s["salesSupply"] == f"{sales:,}", s["salesSupply"])

    # 7) card 2 simple cases
    simple_cases = [
        ("default", 30000000, 15, 0),
        ("mid_15", 50000000, 15, 0),
        ("mid_20", 60000000, 20, 0),
        ("mid_25", 60000000, 25, 0),
        ("mid_30", 60000000, 30, 0),
        ("mid_40", 60000000, 40, 0),
        ("over_104m", 120000000, 40, 0),
        ("boundary_48m", 48000000, 15, 0),
        ("boundary_104m", 104000000, 15, 0),
        ("purchase_deduct", 30000000, 15, 100000),
        ("purchase_over", 30000000, 15, 500000),
        ("odd", 33333333, 15, 0),
        ("zero", 0, 15, 0),
        ("small_1", 1, 15, 0),
    ]
    for name, total, rate, purchase in simple_cases:
        ctx.eval("__reset()")
        ctx.eval("__set('bizType', 'simple')")
        ctx.eval(f"__type('supplyTotal', '{total}')")
        ctx.eval(f"__set('industry', '{rate}')")
        ctx.eval(f"__type('simplePurchase', '{purchase}')")
        s = state()
        eb, er_, ev, en = ref_simple(total, rate, purchase)
        check(f"simple/{name}/base", s["sBase"] == eb, f"got {s['sBase']} want {eb}")
        check(f"simple/{name}/rate", s["sRate"] == er_, f"got {s['sRate']} want {er_}")
        check(f"simple/{name}/vat", s["sVat"] == ev, f"got {s['sVat']} want {ev}")
        check(f"simple/{name}/note", s["sNote"] == en, f"got {s['sNote']} want {en}")
        check(f"simple/{name}/toggle", s["gFields"] == "none" and s["sFields"] == "block"
              and s["gResults"] == "none" and s["sResults"] == "block",
              f"{s['gFields']}/{s['sFields']}/{s['gResults']}/{s['sResults']}")

    # 8) reset restores everything
    ctx.eval("__reset()")
    ctx.eval("__set('calcMode', 'inclusive')")
    ctx.eval("__set('bizType', 'simple')")
    ctx.eval("__type('amount', '9999999')")
    ctx.eval("__type('supplyTotal', '123456789')")
    ctx.eval("__set('industry', '40')")
    ctx.eval("__reset()")
    s = state()
    check("reset/mode", s["calcMode"] == "add" and s["bizType"] == "general" and s["industry"] == "15",
          f"{s['calcMode']}/{s['bizType']}/{s['industry']}")
    check("reset/amount", s["amount"] == "1,000,000", s["amount"])
    check("reset/salesSupply", s["salesSupply"] == "30,000,000" and s["supplyTotal"] == "30,000,000",
          f"{s['salesSupply']}/{s['supplyTotal']}")
    check("reset/supply", s["supply"] == "1,000,000원" and s["vat"] == "100,000원" and s["total"] == "1,100,000원",
          f"{s['supply']}/{s['vat']}/{s['total']}")
    check("reset/payable", s["payable"] == "1,800,000원" and s["payableLabel"] == "납부할 세액", s["payable"])
    check("reset/fields", s["gFields"] == "block" and s["sFields"] == "none", f"{s['gFields']}/{s['sFields']}")

    # 9) calcBtn recalculates
    ctx.eval("__els.amount.value = '2000000'")
    ctx.eval("__calc()")
    s = state()
    check("calcBtn/vat", s["vat"] == "200,000원" and s["total"] == "2,200,000원", f"{s['vat']}/{s['total']}")

    print(f"passed {passed}, failed {len(failures)}")
    for f in failures[:40]:
        print(f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
