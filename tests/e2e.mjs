// 브라우저 E2E: Playwright(chromium). 실행: node tests/e2e.mjs [--shots 폴더]
// Cloudflare Pages 와 같은 규칙(확장자 없는 주소 → .html, _headers 의 CSP)으로 로컬 서버를 띄워 확인한다.
import http from 'node:http';
import { readFileSync, existsSync, statSync, mkdirSync } from 'node:fs';
import { join, dirname, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const root = join(dirname(fileURLToPath(import.meta.url)), '..', 'site');
const shotsDir = process.argv.includes('--shots') ? process.argv[process.argv.indexOf('--shots') + 1] : null;
const CSP = (readFileSync(join(root, '_headers'), 'utf8').match(/Content-Security-Policy: (.+)/) || [])[1];

const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml', '.svg': 'image/svg+xml', '.webp': 'image/webp' };
const server = http.createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const cands = p === '/' ? ['index.html'] : [p.slice(1), p.slice(1) + '.html', p.slice(1).replace(/\/$/, '') + '.html'];
  const f = cands.map((c) => join(root, c)).find((c) => c.startsWith(root) && existsSync(c) && statSync(c).isFile());
  if (!f) { res.writeHead(404, { 'Content-Type': TYPES['.html'] }); return res.end(readFileSync(join(root, '404.html'))); }
  res.writeHead(200, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream', 'Content-Security-Policy': CSP });
  res.end(readFileSync(f));
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const PAGES = ['/', '/corporate', '/personal', '/owner', '/growth', '/ax', '/network', '/diagnostics', '/intelligence', '/about', '/booking',
  '/talent', '/legal/privacy', '/legal/terms', '/legal/scope', '/intelligence/policy-fund-2027', '/intelligence/minimum-wage-2027', '/intelligence/first-meeting'];
const VIEWPORTS = { mobile: { width: 390, height: 844 }, desktop: { width: 1280, height: 800 } };
const results = [];
const check = (name, cond, detail = '') => results.push({ name, pass: !!cond, detail });

const browser = await chromium.launch();
try {
  for (const [vp, viewport] of Object.entries(VIEWPORTS)) {
    const ctx = await browser.newContext({ viewport, deviceScaleFactor: 1 });
    await ctx.route(/cdn\.jsdelivr\.net|fonts\.(googleapis|gstatic)\.com|calendar\.google\.com/, (r) => r.abort());
    const page = await ctx.newPage();
    const errors = [];
    const bad = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error' && /Content Security Policy/.test(m.text())) errors.push(m.text()); });
    page.on('response', (r) => { if (r.status() >= 400 && r.url().startsWith(base)) bad.push(`${r.status()} ${r.url()}`); });

    for (const path of PAGES) {
      errors.length = 0; bad.length = 0;
      const resp = await page.goto(base + path, { waitUntil: 'load' });
      check(`[${vp}] ${path} 200`, resp && resp.status() === 200);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      check(`[${vp}] ${path} 가로 스크롤 없음`, overflow <= 1, `overflow=${overflow}px`);
      check(`[${vp}] ${path} 스크립트·CSP 오류 없음`, errors.length === 0, errors.join(' | '));
      check(`[${vp}] ${path} 깨진 리소스 없음`, bad.length === 0, bad.join(', '));
      check(`[${vp}] ${path} 이미지 alt`, (await page.locator('img:not([alt])').count()) === 0);
      if (shotsDir && ['/', '/intelligence', '/intelligence/policy-fund-2027', '/booking'].includes(path)) {
        mkdirSync(shotsDir, { recursive: true });
        await page.screenshot({ path: join(shotsDir, `${vp}${path.replace(/\//g, '_') || '_home'}.png`), fullPage: true });
      }
    }

    // 모바일 메뉴
    if (vp === 'mobile') {
      await page.goto(base + '/');
      await page.click('.menu-btn');
      check('[mobile] 메뉴 열림', await page.locator('#drawer.open').count() === 1);
      await page.keyboard.press('Escape');
      check('[mobile] 메뉴 닫힘(Esc)', await page.locator('#drawer.open').count() === 0);
    }

    // Intelligence 허브: 필터·검색·구독 동의
    await page.goto(base + '/intelligence');
    const total = await page.locator('#list a, #feat').count();
    await page.click('#cats button[data-cat="policy"]');
    const policyVisible = await page.locator('#list a:visible, #feat:visible').count();
    check(`[${vp}] 허브 카테고리 필터`, policyVisible > 0 && policyVisible < total, `${policyVisible}/${total}`);
    await page.click('#cats button[data-cat="all"]');
    await page.fill('#q', '최저임금');
    check(`[${vp}] 허브 검색`, (await page.locator('#list a:visible, #feat:visible').count()) === 1);
    await page.fill('#q', 'zzzz없는검색어');
    check(`[${vp}] 허브 빈 결과 안내`, await page.locator('#empty').isVisible());
    await page.goto(base + '/intelligence?cat=ax');
    check(`[${vp}] 허브 ?cat= 반영`, (await page.locator('#cats button[data-cat="ax"][aria-pressed="true"]').count()) === 1);

    await page.goto(base + '/intelligence#subscribe');
    await page.evaluate(() => { window.__opened = null; window.HMCP_OPEN = (u) => { window.__opened = u; }; });
    await page.fill('#subEmail', 'reader@test.invalid');
    await page.click('#subForm button');
    check(`[${vp}] 구독: 동의 없이 진행 안 됨`, /동의/.test(await page.textContent('#subNote')) && !(await page.evaluate(() => window.__opened)));
    await page.check('#subAgree');
    await page.click('#subForm button');
    const sub = await page.evaluate(() => window.__opened);
    check(`[${vp}] 구독: 메일 작성으로 연결 (서버 전송 없음)`, sub && sub.startsWith('mailto:dhp.cfo@gmail.com') && decodeURIComponent(sub).includes('reader@test.invalid'), String(sub).slice(0, 60));
    check(`[${vp}] 구독: 완료로 표시하지 않음`, !/완료/.test(await page.textContent('#subForm')));

    // 상담 요청 4단계 → 메일 작성 (가짜 접수 없음)
    await page.goto(base + '/booking');
    await page.evaluate(() => { sessionStorage.clear(); window.__opened = null; window.HMCP_OPEN = (u) => { window.__opened = u; }; });
    await page.click('[data-type="corp"]');
    await page.click('[data-a="next"]');
    await page.click('[data-a="next"]');
    await page.click('.day >> nth=0');
    await page.click('.slot >> nth=0');
    await page.click('[data-a="next"]');
    await page.fill('#name', '시험');
    await page.fill('#tel', '010-0000-0000');
    await page.check('#c1');
    await page.check('#c2');
    await page.click('[data-a="next"]');
    const bk = await page.evaluate(() => window.__opened);
    check(`[${vp}] 상담 요청: 메일 작성으로 연결`, bk && decodeURIComponent(bk).includes('희망 일정'), String(bk).slice(0, 60));
    check(`[${vp}] 상담 요청: 트랙 표시(기업자문)`, bk && decodeURIComponent(bk).includes('[기업자문]'));
    check(`[${vp}] 상담 요청: 확정·접수로 표시하지 않음`, !/접수되었습니다|확인 문자/.test(await page.textContent('main')));

    // 인재 채용 트랙: 별도 경로 표시, 후보자 정보 수집 안내
    await page.goto(base + '/booking');
    await page.evaluate(() => sessionStorage.clear());
    await page.reload();
    await page.evaluate(() => { window.__opened = null; window.HMCP_OPEN = (u) => { window.__opened = u; }; });
    await page.click('[data-type="talent"]');
    await page.click('[data-a="next"]');
    await page.click('[data-a="next"]');
    await page.click('.day >> nth=0');
    await page.click('.slot >> nth=0');
    await page.click('[data-a="next"]');
    await page.fill('#name', '시험');
    await page.fill('#tel', '010-0000-0000');
    await page.check('#c1');
    await page.check('#c2');
    await page.click('[data-a="next"]');
    const tl = decodeURIComponent(String(await page.evaluate(() => window.__opened)));
    check(`[${vp}] 인재 채용: 트랙·별도 계약·후보자 정보 안내`, tl.includes('[인재 채용]') && tl.includes('별도 계약') && tl.includes('후보자 이력서'), tl.slice(0, 80));

    // 글 → 상담 요청: 트랙·참고한 글 전달 (분석 도구 없는 유입 측정)
    await page.goto(base + '/intelligence/minimum-wage-2027');
    check(`[${vp}] v2 글: 선택지 비교·반론·첫 질문 섹션`, (await page.locator('h2:text("선택지 비교")').count()) === 1 && (await page.locator('h2:text("반론과 아직 모르는 것")').count()) === 1 && (await page.locator('td:text("D. 아무것도 하지 않기")').count()) === 1);
    check(`[${vp}] v2 글: 공개 허락 없는 경험 문단 미노출`, (await page.locator('h2:text("현장에서 본 것")').count()) === 0);
    await page.goto(base + '/intelligence/minimum-wage-2027?utm_source=naver_blog&utm_medium=referral&utm_campaign=intel_minimum-wage-2027');
    const cta = await page.getAttribute('.rail .btn-gold', 'href');
    await page.evaluate(() => sessionStorage.removeItem('hmcp_booking'));
    await page.goto(base + cta);
    await page.evaluate(() => { window.__opened = null; window.HMCP_OPEN = (u) => { window.__opened = u; }; });
    await page.click('[data-a="next"]');
    await page.click('.day >> nth=0');
    await page.click('.slot >> nth=0');
    await page.click('[data-a="next"]');
    await page.fill('#name', '시험');
    await page.fill('#tel', '010-0000-0000');
    await page.check('#c1');
    await page.check('#c2');
    await page.click('[data-a="next"]');
    const rf = decodeURIComponent(String(await page.evaluate(() => window.__opened)));
    check(`[${vp}] 글 CTA → 기업자문 트랙 + 참고한 글 기록`, rf.includes('[기업자문]') && rf.includes('참고한 글: minimum-wage-2027') && rf.includes('인건비') && rf.includes('유입: naver_blog / referral / intel_minimum-wage-2027'), rf.slice(0, 120));
    // 글 CTA → 캘린더(주 경로)에도 맥락 한 줄 표시 (캘린더에는 값을 넘길 수 없어 메모 붙여넣기용)
    await page.goto(base + cta);
    const ctxLine = await page.inputValue('#calCtxLine').catch(() => '');
    const ctxBeforeCal = await page.evaluate(() => { const c = document.getElementById('calCtx'); const f = document.querySelector('.bk-cal iframe'); return !!(c && f && (c.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING)); });
    check(`[${vp}] 글 CTA → 캘린더 위 맥락 한 줄(트랙·주제·참고한 글)`, ctxBeforeCal && ctxLine.startsWith('[기업자문]') && ctxLine.includes('인건비') && ctxLine.includes('참고한 글 minimum-wage-2027'), ctxLine);
    await page.goto(base + '/booking');
    await page.evaluate(() => sessionStorage.clear());
    await page.goto(base + '/booking');
    check(`[${vp}] 직접 방문 예약: 맥락 상자 없음`, (await page.locator('#calCtx').count()) === 0);
    await page.goto(base + '/booking?type=corp&topic=' + encodeURIComponent('<img src=x onerror=window.__x=1>주제') + '&ref=bad<ref>');
    const xss = await page.evaluate(() => ({ x: window.__x, imgs: document.querySelectorAll('#calCtx img').length, v: document.getElementById('calCtxLine')?.value || '' }));
    check(`[${vp}] 맥락 상자: 주소 값은 글자로만 표시(스크립트·태그 실행 없음)`, xss.x === undefined && xss.imgs === 0 && !xss.v.includes('<') && !xss.v.includes('bad'), JSON.stringify(xss));
    await page.evaluate(() => sessionStorage.clear());

    // 은퇴자금 계산기: 기준 예시와 경계값 (docs/CALCULATORS.md C-01)
    await page.goto(base + '/personal#calc');
    const setR = (id, v) => page.$eval('#' + id, (el, v) => { el.value = String(v); el.dispatchEvent(new Event('input', { bubbles: true })); }, v);
    await setR('age', 45); await setR('ret', 62); await setR('need', 300); await setR('pen', 120);
    check(`[${vp}] 계산기 C-01 기준 예시 (부족 180만원×336개월=6.0억원)`, (await page.textContent('#r_big')) === '6.0억원' && (await page.textContent('#r_pct')) === '40%', await page.textContent('#r_big'));
    await setR('pen', 300);
    check(`[${vp}] 계산기 C-01 경계 (연금 ≥ 생활비 → 0)`, (await page.textContent('#r_big')) === '0만원' && (await page.textContent('#r_pct')) === '100%', await page.textContent('#r_big'));
    await setR('age', 64); await setR('ret', 50);
    check(`[${vp}] 계산기 C-01 반례 (은퇴 나이 < 현재 나이 → 현재+1세로 보정)`, (await page.textContent('#o_ret')) === '65세', await page.textContent('#o_ret'));

    // 3분 점검 → 결과
    await page.goto(base + '/');
    await page.click('#dx [data-t="corp"]');
    for (let i = 0; i < 6 && !(await page.locator('#dx .dx-res, #dx [data-res]').count()); i++) {
      const opt = page.locator('#dx .dx-opt').first();
      if (!(await opt.count())) break;
      await opt.click();
      const next = page.locator('#dx [data-a="next"]:not([disabled])');
      if (await next.count()) await next.click();
    }
    check(`[${vp}] 3분 점검 진행`, (await page.textContent('#dxStep')) !== '1 / 4');
    await ctx.close();
  }
} finally {
  await browser.close();
  server.close();
}

const failed = results.filter((r) => !r.pass);
for (const r of results) console.log(`${r.pass ? 'PASS' : 'FAIL'} ${r.name}${r.pass || !r.detail ? '' : ' — ' + r.detail}`);
console.log(`\n${results.length - failed.length}/${results.length} PASS`);
process.exit(failed.length ? 1 : 0);
