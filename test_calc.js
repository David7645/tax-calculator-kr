#!/usr/bin/env node
/* index.html 의 계산 로직을 DOM 스텁으로 실행해 검증하는 테스트 (2026-12-15) */
const fs = require('fs');
const path = process.argv[2] || '/workspace/webtools/tax-calculator-kr/index.html';
const html = fs.readFileSync(path, 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
const code = scripts[scripts.length - 1][1];

function El(id) {
  return {
    id, value: '', checked: false, textContent: '', innerHTML: '', selectionStart: 0,
    handlers: {},
    addEventListener(ev, fn) { this.handlers[ev] = fn; },
    scrollIntoView() {},
    setSelectionRange() {},
  };
}
const ids = ['salary','pension','irp','donation','tax','disaster','totalCredit','pensionCredit',
  'donationCredit','pensionDetail','donationDetail','rows','messages','go','reset','result'];
const store = {};
ids.forEach(id => store[id] = El(id));
global.document = { getElementById: id => store[id] };
const results = [];
function run(input) {
  Object.keys(input).forEach(k => {
    if (k === 'disaster') store.disaster.checked = input[k];
    else store[k].value = input[k];
  });
  // input 이벤트로 재계산 유도
  store.salary.handlers['input'].call(store.salary);
  return {
    total: store.totalCredit.innerHTML,
    pension: store.pensionCredit.textContent,
    donation: store.donationCredit.textContent,
    pDetail: store.pensionDetail.textContent,
    dDetail: store.donationDetail.textContent,
    msgs: (store.messages.innerHTML.match(/<b>(.*?)<\/b>/g) || []).map(s => s.replace(/<\/?b>/g, '')),
  };
}
eval(code);

const cases = [
  { name: '기본(5천만·연금400·IRP300·기부20만)', salary: '50,000,000', pension: '4,000,000', irp: '3,000,000', donation: '200,000', tax: '', disaster: false,
    expect: { pension: '1,155,000원', donation: '144,000원', total: '1,299,000' } },
  { name: '연금저축만 900만(한도초과)', salary: '50,000,000', pension: '9,000,000', irp: '0', donation: '0', tax: '', disaster: false,
    expect: { pension: '990,000원', total: '990,000' } },
  { name: '총급여 7천만(13.2%)', salary: '70,000,000', pension: '6,000,000', irp: '3,000,000', donation: '0', tax: '', disaster: false,
    expect: { pension: '1,188,000원', total: '1,188,000' } },
  { name: '기부 100만 일반', salary: '50,000,000', pension: '0', irp: '0', donation: '1,000,000', tax: '', disaster: false,
    expect: { donation: '276,000원' } },
  { name: '기부 100만 특별재난', salary: '50,000,000', pension: '0', irp: '0', donation: '1,000,000', tax: '', disaster: true,
    expect: { donation: '408,000원' } },
  { name: '결정세액 50만(한도 잘림)', salary: '50,000,000', pension: '6,000,000', irp: '3,000,000', donation: '200,000', tax: '500,000', disaster: false,
    expect: { total: '500,000' } },
  { name: '빈 입력', salary: '', pension: '', irp: '', donation: '', tax: '', disaster: false,
    expect: { total: '0', pension: '0원', donation: '0원' } },
];

let fail = 0;
for (const c of cases) {
  const r = run(c);
  const checks = [];
  for (const [k, v] of Object.entries(c.expect)) {
    const got = r[k];
    const ok = String(got).includes(v);
    checks.push(`${k}=${got}${ok ? '' : '  << 기대 ' + v}`);
    if (!ok) fail++;
  }
  console.log((fail ? 'FAIL ' : 'ok   ') + c.name + ' | ' + checks.join(' | '));
  if (c.name.startsWith('기본')) {
    console.log('     상세: ' + r.pDetail + ' / ' + r.dDetail);
    console.log('     안내: ' + r.msgs.join(' || '));
  }
  if (c.name.startsWith('결정세액')) console.log('     안내: ' + r.msgs.join(' || '));
}
console.log(fail === 0 ? '\n전체 통과' : `\n실패 ${fail}건`);
process.exit(fail ? 1 : 0);
