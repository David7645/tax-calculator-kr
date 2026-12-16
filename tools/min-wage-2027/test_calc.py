#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/min-wage-2027/index.html 의 인라인 JS 를 quickjs 로 실행해 계산 결과를 검증한다 (2026-12-16).

DOM 은 최소 스텁으로 대체하고, input 이벤트 핸들러를 직접 호출해 재계산시킨다.
"""
import json
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/min-wage-2027/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
  selectionStart:0, handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; },
  scrollIntoView:function(){}, setSelectionRange:function(){} }; }
['hourly','hoursPerDay','daysPerWeek','monthly','checkHours','btn2027','btn2026','go','reset',
 'totalPay','holidayPay','weeklyPay','dailyPay','monthlyHoursVal','holidayDetail','weeklyDetail',
 'dailyDetail','monthlyDetail','rows','messages','checkHourly','checkDetail','checkMsg']
 .forEach(function(id){ __els[id] = __El(id); });
var document = { getElementById: function(id){ return __els[id]; } };
var window = {};
if(!Number.prototype.toLocaleString || !String([1234567].map(function(v){return v.toLocaleString('ko-KR');})[0]).includes(',')){
  Number.prototype.toLocaleString = function(){ return String(this).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
}
"""

POSTLUDE = r"""
function __wage(input){
  __els.hourly.value = input.hourly;
  __els.hoursPerDay.value = input.hoursPerDay;
  __els.daysPerWeek.value = input.daysPerWeek;
  __els.hourly.handlers['input'].call(__els.hourly);
  return JSON.stringify({
    total: __els.totalPay.innerHTML,
    holiday: __els.holidayPay.textContent,
    weekly: __els.weeklyPay.textContent,
    daily: __els.dailyPay.textContent,
    hours: __els.monthlyHoursVal.textContent,
    rows: __els.rows.innerHTML,
    msgs: [__els.messages.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()]
  });
}
function __check(input){
  __els.monthly.value = input.monthly;
  __els.checkHours.value = input.checkHours;
  __els.monthly.handlers['input'].call(__els.monthly);
  return JSON.stringify({
    hourly: __els.checkHourly.textContent,
    detail: __els.checkDetail.innerHTML,
    msgs: [__els.checkMsg.innerHTML.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()]
  });
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE)
ctx.eval(code)
ctx.eval(POSTLUDE)

CASES = [
    ("기본 2027: 10,700 · 하루 8시간 · 주 5일",
     dict(hourly="10,700", hoursPerDay="8", daysPerWeek="5"),
     dict(total="2,236,300", holiday="85,600원", weekly="513,600원", daily="85,600원", hours="209시간"),
     ["26,835,600원", "2027년 최저임금과 같습니다"]),  # 26,835,600원은 rows(연봉)에서 확인
    ("단시간 20시간: 10,700 · 하루 4시간 · 주 5일",
     dict(hourly="10,700", hoursPerDay="4", daysPerWeek="5"),
     dict(total="1,115,860", holiday="42,800원", weekly="256,800원", daily="42,800원", hours="104.3시간"),
     ["2027년 최저임금과 같습니다"]),
    ("주 15시간 경계: 10,700 · 하루 3시간 · 주 5일",
     dict(hourly="10,700", hoursPerDay="3", daysPerWeek="5"),
     dict(total="836,890", holiday="32,100원", weekly="192,600원", hours="78.2시간"), []),
    ("주 12시간 (15시간 미만): 10,700 · 하루 3시간 · 주 4일",
     dict(hourly="10,700", hoursPerDay="3", daysPerWeek="4"),
     dict(total="557,930", holiday="0원", weekly="128,400원", hours="52.1시간"),
     ["주 소정근로시간이 15시간 미만입니다"]),
    ("2026년 최저임금: 10,320 · 주 40시간",
     dict(hourly="10,320", hoursPerDay="8", daysPerWeek="5"),
     dict(total="2,156,880", holiday="82,560원", hours="209시간"),
     ["2026년 최저임금 기준입니다"]),
    ("최저임금 미달: 10,000 · 주 40시간",
     dict(hourly="10,000", hoursPerDay="8", daysPerWeek="5"),
     dict(total="2,090,000"),
     ["10,700원보다 700원 낮습니다", "월 146,300원이 부족"]),
    ("주 45시간: 10,700 · 하루 9시간 · 주 5일",
     dict(hourly="10,700", hoursPerDay="9", daysPerWeek="5"),
     dict(holiday="85,600원", weekly="567,100원", hours="230.3시간"),
     ["주 40시간을 넘는 근무입니다"]),
    ("빈 입력",
     dict(hourly="", hoursPerDay="", daysPerWeek=""),
     dict(total="0", holiday="0원", weekly="0원", hours="0시간"),
     ["시급과 근무시간을 입력해 주세요"]),
]

fails = 0
for name, inp, expect, msg_expect in CASES:
    got = json.loads(ctx.eval("__wage(%s)" % json.dumps(inp)))
    problems = []
    for k, v in expect.items():
        if v not in str(got[k]):
            problems.append("%s=%s (기대 %s)" % (k, str(got[k])[:120], v))
    hay = " | ".join(got["msgs"]) + " " + str(got.get("rows", ""))
    for m in msg_expect:
        if m not in hay:
            problems.append("메시지/표에 '%s' 없음 (실제: %s)" % (m, hay[:300]))
    status = "FAIL" if problems else "ok  "
    if problems:
        fails += 1
    print("%s %s" % (status, name))
    print("      월급 %s / 주휴수당 %s / 주급 %s / 일급 %s / 월시간 %s" % (
        re.sub("<.*?>", "", got["total"]), got["holiday"], got["weekly"], got["daily"], got["hours"]))
    if problems:
        print("      문제: " + ", ".join(problems))
    if got["msgs"]:
        print("      안내: " + " | ".join(got["msgs"]))

print()
print("== 월급 → 시급 환산·최저임금 확인 ==")
CHECK_CASES = [
    ("월 2,236,300 · 주 40시간 → 최저임금과 동일",
     dict(monthly="2,236,300", checkHours="40"),
     dict(hourly="10,700원"), ["2027년 최저임금과 같습니다"]),
    ("월 2,500,000 · 주 40시간 → 충족",
     dict(monthly="2,500,000", checkHours="40"),
     dict(hourly="11,962원"), ["최저임금을 충족합니다"]),
    ("월 2,100,000 · 주 40시간 → 미달",
     dict(monthly="2,100,000", checkHours="40"),
     dict(hourly="10,048원"), ["미달할 소지가 있습니다", "136,300원 부족"]),
    ("월 1,115,860 · 주 20시간 → 충족",
     dict(monthly="1,115,860", checkHours="20"),
     dict(hourly="10,700원"), ["2027년 최저임금과 같습니다"]),
    ("빈 입력",
     dict(monthly="", checkHours=""),
     dict(hourly="-"), ["월 급여와 주 소정근로시간을 입력해 주세요"]),
]
for name, inp, expect, msg_expect in CHECK_CASES:
    got = json.loads(ctx.eval("__check(%s)" % json.dumps(inp)))
    problems = []
    for k, v in expect.items():
        if v not in str(got[k]):
            problems.append("%s=%s (기대 %s)" % (k, got[k], v))
    hay = " | ".join(got["msgs"]) + " " + str(got.get("detail", ""))
    for m in msg_expect:
        if m not in hay:
            problems.append("메시지에 '%s' 없음 (실제: %s)" % (m, hay[:300]))
    status = "FAIL" if problems else "ok  "
    if problems:
        fails += 1
    print("%s %s" % (status, name))
    print("      환산 시급 %s" % got["hourly"])
    if problems:
        print("      문제: " + ", ".join(problems))
    if got["msgs"]:
        print("      안내: " + " | ".join(got["msgs"]))

print()
print("전체 통과" if fails == 0 else "실패 %d건" % fails)
sys.exit(1 if fails else 0)
