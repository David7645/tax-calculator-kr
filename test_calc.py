#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""index.html 의 인라인 JS 를 quickjs 로 실행해 계산 결과를 검증한다 (2026-12-15).

DOM 은 최소 스텁으로 대체하고, input 이벤트 핸들러를 직접 호출해 재계산시킨다.
"""
import json
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/webtools/tax-calculator-kr/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
  selectionStart:0, handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; },
  scrollIntoView:function(){}, setSelectionRange:function(){} }; }
['salary','pension','irp','donation','tax','disaster','totalCredit','pensionCredit',
 'donationCredit','pensionDetail','donationDetail','rows','messages','go','reset','result']
 .forEach(function(id){ __els[id] = __El(id); });
var document = { getElementById: function(id){ return __els[id]; } };
var window = {};
if(!Number.prototype.toLocaleString || !String([1234567].map(function(v){return v.toLocaleString('ko-KR');})[0]).includes(',')){
  var __orig = Number.prototype.toLocaleString;
  Number.prototype.toLocaleString = function(){ return String(this).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
}
"""

POSTLUDE = r"""
function __run(input){
  Object.keys(input).forEach(function(k){
    if(k === 'disaster'){ __els.disaster.checked = input[k]; }
    else { __els[k].value = input[k]; }
  });
  __els.salary.handlers['input'].call(__els.salary);
  return JSON.stringify({
    total: __els.totalCredit.innerHTML,
    pension: __els.pensionCredit.textContent,
    donation: __els.donationCredit.textContent,
    pDetail: __els.pensionDetail.textContent,
    dDetail: __els.donationDetail.textContent,
    msgs: (__els.messages.innerHTML.match(/<b>(.*?)<\/b>/g) || []).map(function(s){ return s.replace(/<\/?b>/g,''); })
  });
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE)
ctx.eval(code)
ctx.eval(POSTLUDE)

CASES = [
    ("기본: 5,000만 · 연금400+IRP300 · 기부20만",
     dict(salary="50,000,000", pension="4,000,000", irp="3,000,000", donation="200,000", tax="", disaster=False),
     dict(pension="1,155,000원", donation="144,000원", total="1,299,000")),
    ("연금저축만 900만 (한도 초과)",
     dict(salary="50,000,000", pension="9,000,000", irp="0", donation="0", tax="", disaster=False),
     dict(pension="990,000원", total="990,000")),
    ("총급여 7,000만 (13.2%)",
     dict(salary="70,000,000", pension="6,000,000", irp="3,000,000", donation="0", tax="", disaster=False),
     dict(pension="1,188,000원", total="1,188,000")),
    ("기부 100만 일반 (16.5%)",
     dict(salary="50,000,000", pension="0", irp="0", donation="1,000,000", tax="", disaster=False),
     dict(donation="276,000원")),
    ("기부 100만 특별재난지역 (33%)",
     dict(salary="50,000,000", pension="0", irp="0", donation="1,000,000", tax="", disaster=True),
     dict(donation="408,000원")),
    ("결정세액 50만 (세액 한도로 잘림)",
     dict(salary="50,000,000", pension="6,000,000", irp="3,000,000", donation="200,000", tax="500,000", disaster=False),
     dict(total="500,000")),
    ("기부 2,500만 (연 2,000만 한도)",
     dict(salary="50,000,000", pension="0", irp="0", donation="25,000,000", tax="", disaster=False),
     dict()),
    ("빈 입력",
     dict(salary="", pension="", irp="", donation="", tax="", disaster=False),
     dict(total="0", pension="0원", donation="0원")),
]

fails = 0
for name, inp, expect in CASES:
    got = json.loads(ctx.eval("__run(%s)" % json.dumps(inp)))
    problems = []
    for k, v in expect.items():
        if v not in str(got[k]):
            problems.append("%s=%s (기대 %s)" % (k, got[k], v))
    status = "FAIL" if problems else "ok  "
    if problems:
        fails += 1
    print("%s %s" % (status, name))
    print("      공제: 연금 %s / 기부 %s / 합계 %s" % (got["pension"], got["donation"], re.sub("<.*?>", "", got["total"])))
    if problems:
        print("      문제: " + ", ".join(problems))
    if name.startswith("기본") or name.startswith("결정세액") or name.startswith("기부 2,500만"):
        print("      안내: " + " | ".join(got["msgs"]))
        print("      상세: " + got["pDetail"] + " || " + got["dDetail"])

print()
print("전체 통과" if fails == 0 else "실패 %d건" % fails)
sys.exit(1 if fails else 0)
