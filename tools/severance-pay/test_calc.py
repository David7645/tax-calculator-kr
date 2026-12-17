#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/severance-pay/index.html 의 인라인 JS 를 quickjs 로 실행해 퇴직금 계산을 검증한다 (2026-12-17).

DOM 은 최소 스텁으로 대체하고, 금액/날짜 input 의 change 핸들러(또는 계산 버튼)를 호출해 재계산시킨다.
기대값은 파이썬에서 같은 산식으로 독립 계산해 대조한다.
"""
import datetime as dt
import html as htmllib
import json
import re
import sys

import quickjs

PATH = sys.argv[1] if len(sys.argv) > 1 else "/workspace/repos/tax-calculator-kr/tools/severance-pay/index.html"
html = open(PATH, encoding="utf-8").read()
scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
code = scripts[-1]

IDS = ["startDate", "endDate", "pay3m", "bonus", "annualLeave", "weeklyHours", "dailyOrdinary",
       "totalPay", "daysVal", "daysDetail", "periodVal", "periodDetail", "avgVal", "avgDetail",
       "tenureVal", "tenureDetail", "rows", "messages", "go", "reset", "btn40", "btn20", "btn15"]

PRELUDE = r"""
var __els = {};
function __El(id){ return { id:id, value:'', checked:false, textContent:'', innerHTML:'',
  handlers:{},
  addEventListener:function(e,f){ this.handlers[e]=f; } }; }
__IDS__.forEach(function(id){ __els[id] = __El(id); });
var document = {
  readyState: 'complete',
  getElementById: function(id){ return __els[id] || null; },
  addEventListener: function(){}
};
var window = {};
Number.prototype.toLocaleString = function(){
  var s = String(Math.abs(this) === Math.abs(this) ? this : this);
  var neg = s.charAt(0) === '-';
  if(neg) s = s.slice(1);
  var parts = s.split('.');
  parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (neg ? '-' : '') + parts.join('.');
};
""".replace("__IDS__", json.dumps(IDS))

POSTLUDE = r"""
function __setMoney(id, v){ __els[id].value = v; }
function __run(input){
  __els.startDate.value = input.start;
  __els.endDate.value = input.end;
  __els.pay3m.value = input.pay3m;
  __els.bonus.value = input.bonus;
  __els.annualLeave.value = input.leave;
  __els.weeklyHours.value = input.weekly;
  __els.dailyOrdinary.value = input.ordinary;
  __els.go.handlers['click'].call(__els.go);
  var strip = function(h){ return String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim(); };
  return JSON.stringify({
    total: __els.totalPay.innerHTML,
    days: __els.daysVal.textContent,
    daysDetail: __els.daysDetail.textContent,
    period: __els.periodVal.textContent,
    periodDetail: __els.periodDetail.textContent,
    avg: __els.avgVal.textContent,
    avgDetail: __els.avgDetail.textContent,
    tenure: __els.tenureVal.textContent,
    rows: strip(__els.rows.innerHTML),
    msgs: strip(__els.messages.innerHTML)
  });
}
"""

ctx = quickjs.Context()
ctx.eval(PRELUDE + code + POSTLUDE)


def run(start, end, pay3m="9,000,000", bonus="0", leave="0", weekly="40", ordinary=""):
    js = "__run(" + json.dumps({
        "start": start, "end": end, "pay3m": pay3m, "bonus": bonus,
        "leave": leave, "weekly": weekly, "ordinary": ordinary}) + ")"
    return json.loads(ctx.eval(js))


def won(n):
    return f"{n:,}원"


def comma(n):
    return f"{n:,}"


def plain(s):
    return htmllib.unescape(s)


# ── 독립 계산 (같은 산식) ──────────────────────────────────────────────
def months_before(d, n):
    y, m = d.year, d.month - n
    while m <= 0:
        m += 12
        y -= 1
    last = (dt.date(y + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, min(d.day, last))


def expect(start, end, base, bonus, leave, weekly):
    tenure = (end - start).days + 1
    p_end = end - dt.timedelta(days=1)
    p_start = months_before(end, 3)
    if p_start < start:
        p_start = start
    if p_end < p_start:
        p_end = p_start
    days = max((p_end - p_start).days + 1, 1)
    bonus_in = bonus * 3 / 12
    leave_in = leave * 3 / 12
    total = base + bonus_in + leave_in
    avg = total / days
    pay = round(avg * 30 * tenure / 365)
    eligible = tenure >= 365 and weekly >= 15
    return {
        "tenure": tenure, "period_days": days, "avg": avg, "pay": pay,
        "eligible": eligible, "bonus_in": bonus_in, "leave_in": leave_in,
        "wage_total": total, "period_start": p_start, "period_end": p_end,
    }


cases = []
def check(name, got, cond, detail=""):
    cases.append((name, bool(cond), detail or ""))
    if not cond:
        print(f"  FAIL {name} :: {detail}\n        got={json.dumps(got, ensure_ascii=False)[:600]}")


# 1) 기본값
g = run("2023-01-02", "2026-12-31", "9,000,000", "4,000,000", "0", "40")
e = expect(dt.date(2023, 1, 2), dt.date(2026, 12, 31), 9_000_000, 4_000_000, 0, 40)
check("1 재직일수", g, g["days"] == f"{e['tenure']:,}일", f"{g['days']} / {e['tenure']:,}일")
check("1 산정기간 총일수", g, g["period"] == f"{e['period_days']:,}일", f"{g['period']} / {e['period_days']}일")
check("1 1일 평균임금", g, g["avg"] == won(int(e["avg"])), f"{g['avg']} / {won(int(e['avg']))}")
check("1 퇴직금", g, g["total"] == f"{comma(e['pay'])}<small>원</small>", f"{g['total']} / {e['pay']:,}")
check("1 지급대상 안내", g, "지급 조건 충족" in plain(g["msgs"]), plain(g["msgs"])[:200])

# 2) 상여금·연차수당 3/12 (지팡이 예시: 9,000,000 + 4,000,000 + 600,000, 92일, 재직 1,095일 → 9,929,348)
end = dt.date(2026, 9, 6)
start = end - dt.timedelta(days=1094)
g = run(start.isoformat(), end.isoformat(), "9,000,000", "4,000,000", "600,000", "40")
e = expect(start, end, 9_000_000, 4_000_000, 600_000, 40)
check("2 재직일수 1,095", g, g["days"] == "1,095일", g["days"])
check("2 산정기간 92일", g, g["period"] == "92일", g["period"])
check("2 상여금 1,000,000", g, "상여금 산입 1,000,000원" in plain(g["rows"]) or "1,000,000원" in plain(g["rows"]), plain(g["rows"])[:300])
check("2 퇴직금 9,929,348", g, g["total"] == "9,929,348<small>원</small>", g["total"])
check("2 임금총액 10,150,000", g, "10,150,000원" in plain(g["rows"]), plain(g["rows"])[:300])

# 3) 1년 미만 → 지급 대상 아님, 표시 금액 0원
g = run("2026-03-02", "2026-12-31", "9,000,000", "0", "0", "40")
e = expect(dt.date(2026, 3, 2), dt.date(2026, 12, 31), 9_000_000, 0, 0, 40)
check("3 1년 미만 금액 0원", g, g["total"] == "0<small>원</small>", g["total"])
check("3 1년 미만 안내", g, "1년 미만" in plain(g["msgs"]), plain(g["msgs"])[:200])
check("3 재직일수", g, g["days"] == f"{e['tenure']:,}일", g["days"])

# 4) 주 15시간 미만 → 지급 대상 아님
g = run("2023-01-02", "2026-12-31", "3,000,000", "0", "0", "12")
check("4 주 12시간 대상 아님", g, g["total"] == "0<small>원</small>", g["total"])
check("4 주 12시간 안내", g, "15시간 미만" in plain(g["msgs"]), plain(g["msgs"])[:200])

# 5) 주 15시간 경계 → 대상
g = run("2024-01-01", "2026-12-31", "4,500,000", "0", "0", "15")
e = expect(dt.date(2024, 1, 1), dt.date(2026, 12, 31), 4_500_000, 0, 0, 15)
check("5 주 15시간 대상", g, g["total"] == f"{comma(e['pay'])}<small>원</small>", f"{g['total']} / {e['pay']:,}")

# 6) 통상임금 대체 (평균임금 50,000 < 통상임금 96,000)
g = run("2023-01-02", "2026-12-31", "4,600,000", "0", "0", "40", "96,000")
check("6 통상임금 안내", g, "통상임금 적용" in plain(g["msgs"]), plain(g["msgs"])[:300])
check("6 적용 1일 임금", g, "96,000원" in plain(g["rows"]), plain(g["rows"])[:300])
e = expect(dt.date(2023, 1, 2), dt.date(2026, 12, 31), 4_600_000, 0, 0, 40)
check("6 통상임금 기준 퇴직금", g, g["total"] == f"{comma(round(96000 * 30 * e['tenure'] / 365))}<small>원</small>", g["total"])

# 7) 통상임금이 평균임금보다 작으면 그대로 평균임금
g = run("2023-01-02", "2026-12-31", "9,000,000", "0", "0", "40", "50,000")
e = expect(dt.date(2023, 1, 2), dt.date(2026, 12, 31), 9_000_000, 0, 0, 40)
check("7 평균임금 우선", g, g["total"] == f"{comma(e['pay'])}<small>원</small>", f"{g['total']} / {e['pay']:,}")
check("7 통상임금 안내 없음", g, "통상임금 적용" not in plain(g["msgs"]), plain(g["msgs"])[:200])

# 8) 300만원 이하 → 일반 계좌 안내
g = run("2024-01-01", "2025-06-30", "2,400,000", "0", "0", "40")
e = expect(dt.date(2024, 1, 1), dt.date(2025, 6, 30), 2_400_000, 0, 0, 40)
check("8 300만원 이하 금액", g, g["total"] == f"{comma(e['pay'])}<small>원</small>", f"{g['total']} / {e['pay']:,}")
check("8 일반 계좌 안내", g, "일반 계좌" in plain(g["msgs"]), plain(g["msgs"])[:300])

# 9) 300만원 초과 → IRP 안내
g = run("2023-01-02", "2026-12-31", "9,000,000", "0", "0", "40")
check("9 IRP 안내", g, "IRP 계정으로 이전" in plain(g["msgs"]), plain(g["msgs"])[:300])

# 10) 근무 3개월 미만 (1년 미만이므로 대상 아님) — 산정기간이 입사일부터
g = run("2026-11-01", "2026-12-31", "1,500,000", "0", "0", "40")
e = expect(dt.date(2026, 11, 1), dt.date(2026, 12, 31), 1_500_000, 0, 0, 40)
check("10 3개월 미만 총일수", g, g["period"] == f"{e['period_days']:,}일", f"{g['period']} / {e['period_days']}")
check("10 3개월 미만 1일 평균", g, g["avg"] == won(int(e["avg"])), f"{g['avg']} / {won(int(e['avg']))}")

# 11) 날짜 미입력 / 역순
g = run("", "2026-12-31")
check("11 날짜 미입력 안내", g, "모두 입력" in plain(g["msgs"]), plain(g["msgs"])[:200])
g = run("2026-12-31", "2026-01-01")
check("11 역순 안내", g, "빠릅니다" in plain(g["msgs"]), plain(g["msgs"])[:200])

# 12) 금액 0원(무급) → 0원, 오류 없음
g = run("2023-01-02", "2026-12-31", "0", "0", "0", "40")
check("12 임금 0원", g, g["total"] == "0<small>원</small>", g["total"])

# 13) 산정기간 일수는 89~92 범위 (여러 퇴사일)
bad = []
for m in range(1, 13):
    for d in (1, 15, 28):
        try:
            end = dt.date(2026, m, d)
        except ValueError:
            continue
        gg = run("2020-01-01", end.isoformat(), "9,000,000", "0", "0", "40")
        days = int(gg["period"].replace("일", "").replace(",", ""))
        if not (89 <= days <= 92):
            bad.append((end.isoformat(), days))
check("13 산정기간 89~92일", bad, not bad, str(bad))

passed = sum(1 for _, ok, _ in cases if ok)
print(f"\n{passed}/{len(cases)} 통과")
if passed != len(cases):
    sys.exit(1)
