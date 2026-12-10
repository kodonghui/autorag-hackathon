// 덱(deck/index.html)을 1920×1080으로 처음부터 끝까지 자동 재생하며 화면 프레임(CDP screencast, JPEG)과 단계 시작 시각을 기록함.
// 쓰는 법: node record.cjs <playwright-core 경로> <chrome 실행 파일> <출력 폴더>
// 결과: <출력 폴더>/frames/*.jpg, frames.json([파일, 초]), steps.json(각 단계 시작 초, 첫 단계 = 0 기준은 make_video.py가 맞춤)
const path = require('path'), fs = require('fs');
const [pwPath, exe, out] = process.argv.slice(2);
const { chromium } = require(pwPath);
(async () => {
  const fdir = path.join(out, 'frames'); fs.mkdirSync(fdir, { recursive: true });
  const browser = await chromium.launch({ executablePath: exe, args: ['--autoplay-policy=no-user-gesture-required', '--no-sandbox', '--hide-scrollbars'] });
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await page.addInitScript(() => {
    window.__steps = []; let last = -1;
    setInterval(() => { try { if (typeof POS !== 'undefined' && POS !== last) { last = POS; window.__steps.push([POS, Date.now()]) }
      const g = document.getElementById('gate'); if (g && g.classList.contains('on')) window.__blocked = true } catch (e) {} }, 10);
  });
  const cdp = await ctx.newCDPSession(page);
  const frames = []; let n = 0, writing = [];
  cdp.on('Page.screencastFrame', f => {
    const name = String(n++).padStart(6, '0') + '.jpg';
    frames.push([name, f.metadata.timestamp * 1000]);
    writing.push(fs.promises.writeFile(path.join(fdir, name), Buffer.from(f.data, 'base64')));
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  await page.goto('file://' + path.resolve(__dirname, '../deck/index.html'));
  const total = await page.evaluate(() => SEQ.length);
  for (;;) {
    await page.waitForTimeout(300);
    const st = await page.evaluate(() => ({ pos: POS, ended: au.ended, a: !!SEQ[POS].a, blk: !!window.__blocked }));
    if (st.blk) { console.error('막힘: 자동 재생이 막혀 gate가 열림'); process.exitCode = 2; break; }
    if (st.pos === total - 1 && (!st.a || st.ended)) break;
  }
  const endMs = Date.now() + 400;
  await page.waitForTimeout(800);
  await cdp.send('Page.stopScreencast');
  await Promise.all(writing);
  const steps = await page.evaluate(() => window.__steps);
  await browser.close();
  fs.writeFileSync(path.join(out, 'frames.json'), JSON.stringify(frames));
  fs.writeFileSync(path.join(out, 'steps.json'), JSON.stringify({ total, endMs, steps: steps.map(([k, t]) => ({ pos: k, ms: t })) }, null, 1));
  console.log('frames', frames.length, 'steps', steps.length, 'of', total, 'length s', ((endMs - steps[0][1]) / 1000).toFixed(2));
})().catch(e => { console.error(e); process.exit(1) });
