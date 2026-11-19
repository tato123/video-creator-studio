#!/usr/bin/env node
/* Films the web pages a script talks about, as 16:9 clips for its voice-over lines. A line of lines.json whose frame is
   "browser:<cue>" names a page and the words on it to point at:

     {"kind": "vo", "graphic": "Browser", "frame": "browser:parker", "url": "https://...", "highlight": "words on the page", "src": [0]}

   For each such line a real browser (Chromium, through Playwright) opens the page at 1920x1080, finds the words, brings them
   to the middle of the screen and takes two pictures at twice the output size: the page as it is, and the page with the words
   marked. The clip is drawn from those two pictures as a function of time: the whole view, a push in on the words, then the
   mark. It is written to edit/clips/<line id>.mp4, which is where the cutter looks for the picture of a voice-over line; the
   cutter holds the last frame for as long as the line lasts, so nothing here depends on the takes.

     node visuals/browser-pages.js <project folder> [--only b02-p1,b02-p2] [--show] [--open] [--profile DIR]

     --show     film in a visible window instead of a hidden one (the same browser either way)
     --open     do not film: open the pages in a visible window and wait until it is closed. For signing in to a site (X) or
                dismissing something by hand. The profile is kept, so the filming run is signed in too.
     --profile  where that browser profile lives (default: .studio/browser-profile beside the project list, never in git)

   Optional per line:  "hide": ["css selector", ...]  elements to take off the page before filming
                       "focus": "css selector"        the block the push-in frames (default: the paragraph, post or table around the words)
                       "page": 3                      for a PDF, the page to show when the words are not given or not found by text
   A PDF is drawn with pdf.js as a sheet on a grey desk, because a hidden browser cannot show its own PDF viewer.

   Nothing is clicked, typed or accepted on any page. Cookie banners and sign-in bars are hidden with CSS, not answered.
   edit/browser.json records, for every line, what was found; a line whose words are not on the page gets no clip and the run
   ends with an error naming it. Exit code 3 means the browser itself is not installed. */
const fs = require('fs'), path = require('path'), { spawnSync } = require('child_process');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; }, has = (k) => process.argv.includes('--' + k);
const root = process.argv[2] && path.resolve(process.argv[2]); if (!root || root.startsWith('--')) { console.error('usage: browser-pages.js <project folder> [--only ids] [--show] [--open]'); process.exit(2); }
const HOME = process.env.STUDIO_HOME || path.join(__dirname, '..'), W = 1920, H = 1080, FPS = 30, sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = path.resolve(arg('profile', process.env.STUDIO_BROWSER_PROFILE || path.join(path.dirname(process.env.STUDIO_REGISTRY || path.join(HOME, '.studio', 'projects.json')), 'browser-profile')));
const cfg = JSON.parse(fs.readFileSync(path.join(root, 'studio.project.json'), 'utf8')), at = (k, d) => path.resolve(root, cfg[k] || d);
const editDir = process.env.STUDIO_EDIT || at('edit', 'edit'), work = path.join(process.env.STUDIO_WORK || at('work', 'work'), 'browser'), clips = path.join(editDir, 'clips');

function lines() {                                    // the browser lines of the plan, with the ids the rest of the studio uses
  const plan = JSON.parse(fs.readFileSync(at('lines', 'lines.json'), 'utf8')), out = [];
  for (const b of Object.keys(plan.beats || {}).sort((x, y) => x - y)) (plan.beats[b].lines || []).forEach((l, i) => { if (String(l.frame || '').startsWith('browser:')) out.push(Object.assign({ id: 'b' + String(b).padStart(2, '0') + '-p' + (i + 1) }, l)); });
  return out;
}

// What is taken off a page before filming. Per site: the parts that are the viewer's own (X shows the signed-in account in
// its side bars) or that sit over the text. Everything here is hidden with CSS; nothing is clicked.
const SITES = {
  'x.com': ['header[role=banner]', '[data-testid=sidebarColumn]', '[data-testid=BottomBar]', '[data-testid=DMDrawer]', '[data-testid=GrokDrawer]', '#layers [role=dialog]', '[data-testid="card.wrapper"]', '[data-testid=inline_reply_offscreen]', '[data-testid=chat-drawer-root]'],
  'github.com': ['.js-consent-banner', '.flash-full'],
  'arxiv.org': ['.slider-wrapper', '#cu-identity'],
};
// With its side bars hidden X leaves the post at the left edge; this puts the column back in the middle.
const SITE_CSS = { 'x.com': 'main[role=main]{margin:0 auto!important;flex-grow:0!important}main[role=main]>div{width:600px!important}' };
const BASE_CSS = '*{scroll-behavior:auto!important;caret-color:transparent!important}::-webkit-scrollbar{display:none}::highlight(studio-film){background-color:#ffe45c;color:#111}';

/* Runs in the page. Finds the words (ignoring case, kinds of quote and runs of spaces), scrolls them to the middle, and
   answers with where they are and the block around them. With mark=true it paints them, through the CSS highlight API, so the
   page's own elements are not touched. */
function locate([words, focus, mark]) {
  const flat = (s) => s.replace(/[‘’′]/g, "'").replace(/[“”]/g, '"').replace(/ /g, ' ').toLowerCase();
  const seen = (e) => { for (let x = e; x && x.nodeType === 1; x = x.parentElement) { const c = getComputedStyle(x); if (c.display === 'none' || c.visibility === 'hidden') return false; } return true; };
  const box = (r) => [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 10) / 10);
  if (!words) return { found: true, hl: null, block: null, at: [scrollX, scrollY] };
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), nodes = [], map = []; let text = '', gap = true;      // map: for every character of `text`, [node index, offset in the node]
  while (w.nextNode()) {
    const n = w.currentNode, p = n.parentElement; if (!p || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|TEXTAREA)$/.test(p.tagName) || !n.data.trim() || !seen(p)) continue;
    nodes.push(n);                                    // nothing is added between two elements: a word split over two spans (a link inside a sentence) stays one word
    for (let i = 0; i < n.data.length; i++) { const sp = /\s/.test(n.data[i]); if (sp && gap) continue; text += sp ? ' ' : flat(n.data[i]); map.push([nodes.length - 1, i]); gap = sp; }
  }
  const want = flat(words).replace(/\s+/g, ' ').trim(), span = (i, end) => { const a = map[i], b = map[end], c = document.createRange(); c.setStart(nodes[a[0]], a[1]); c.setEnd(nodes[b[0]], b[1] + 1); return c; };
  let r = null, any = false;                          // the first place the words can actually be seen: pages repeat their text in headings kept for screen readers (X does), one pixel big
  let sized = null;
  for (let i = text.indexOf(want); i >= 0 && !r; i = text.indexOf(want, i + 1)) {
    const c = span(i, i + want.length - 1), host = c.startContainer.parentElement; any = true; host.scrollIntoView({ block: 'center', inline: 'nearest' });
    const q = c.getClientRects()[0] || c.getBoundingClientRect(); if (q.width <= 12 || q.height <= 6) continue; sized = sized || c;
    const hit = document.elementFromPoint(q.left + Math.min(q.width / 2, 24), q.top + q.height / 2);          // what is really drawn there: a clipped copy is not
    if (hit && (host.contains(hit) || hit.contains(host) && hit.closest('article,p,li,td,blockquote,pre,h1,h2,h3,span,a,code,strong,em,b'))) r = c;
  }
  r = r || sized;
  if (!r && !any) {                                   // again without any spaces: paragraphs that touch, or a line break inside the words
    const need = want.replace(/ /g, ''), j = text.replace(/ /g, '').indexOf(need);
    if (j >= 0) { let k = 0, c = 0; for (; c < j; k++) if (text[k] !== ' ') c++; while (text[k] === ' ') k++; const i = k; for (c = 0; c < need.length; k++) if (text[k] !== ' ') c++; r = span(i, k - 1); }
  }
  if (!r) return { found: false, chars: text.length, start: any ? 'the words are there but not visible' : text.slice(0, 160) };
  const el = r.startContainer.parentElement; el.scrollIntoView({ block: 'center', inline: 'nearest' });
  const blk = (focus && document.querySelector(focus)) || el.closest('article,blockquote,table,pre,figure,li,p,h1,h2,h3,dd,td') || el;
  if (mark && window.CSS && CSS.highlights) CSS.highlights.set('studio-film', new Highlight(r));
  return { found: true, hl: box(r.getBoundingClientRect()), block: box(blk.getBoundingClientRect()), tag: blk.tagName, title: document.title, said: r.toString().replace(/\s+/g, ' ').slice(0, 200) };
}

/* Runs in the page: hides what covers the text and is not part of it. Site rules, the line's own rules, and anything fixed to
   the window that talks about cookies or asks to sign in. Answers with how many elements it hid. */
function tidy([selectors]) {
  let n = 0; const off = (e) => { e.style.setProperty('display', 'none', 'important'); n++; };
  for (const s of selectors) { try { document.querySelectorAll(s).forEach(off); } catch (e) { /* a selector this page's engine does not know */ } }
  for (const e of document.querySelectorAll('body *')) { const c = getComputedStyle(e); if ((c.position === 'fixed' || c.position === 'sticky') && c.display !== 'none' && e.offsetHeight < innerHeight * 0.7 && /cookie|consent|sign in to|log in to|accept all/i.test(e.innerText || '')) off(e); }
  return n;
}

/* The part of the 1920x1080 view the clip ends on: wide enough for the block the words are in (up to 1200, or a wide block
   of small type stays unreadable; then it centres on the words), never closer than 2x (the
   pictures are twice the output size, so that is as far as it stays sharp), centred on the words. */
function view(f) {
  const hl = f.hl, blk = f.block || hl; if (!hl) return [0, 0, W];
  const w = Math.max(W / 2, Math.min(W, Math.max(hl[2] + 240, Math.min(blk[2], 1000) + 200))), h = w * H / W;
  const cx = blk[2] <= w ? blk[0] + blk[2] / 2 : hl[0] + hl[2] / 2, cy = hl[1] + hl[3] / 2;
  return [Math.round(Math.max(0, Math.min(W - w, cx - w / 2))), Math.round(Math.max(0, Math.min(H - h, cy - h / 2))), Math.round(w)];
}

// The clip, as a function of time: hold the whole view, push in, pause, mark the words, hold. Only pictures that differ are
// drawn; a hold is one picture shown for longer.
const T = { wide: 0.7, push: 0.9, beat: 0.2, mark: 0.3, hold: 1.2 }, ease = (u) => (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
const STAGE = '<!doctype html><meta charset=utf-8><style>html,body{margin:0;background:#fff;overflow:hidden}#s{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0;will-change:transform}img{position:absolute;left:0;top:0;width:1920px;height:1080px}</style>'
  + '<div id=s><img id=a src=a.png><img id=b src=b.png style="opacity:0"></div><script>window.draw=(v,z,m)=>{const k=1920/(1920+(v[2]-1920)*z);document.getElementById("s").style.transform="scale("+k+") translate("+(-v[0]*z)+"px,"+(-v[1]*z)+"px)";document.getElementById("b").style.opacity=m;};</script>';

async function clip(ctx, dir, v, out) {
  const pg = await ctx.newPage(), frames = path.join(dir, 'frames'); fs.rmSync(frames, { recursive: true, force: true }); fs.mkdirSync(frames, { recursive: true });
  await pg.route('http://studio.film/**', (r) => { const f = new URL(r.request().url()).pathname.slice(1); return f === 'stage.html' ? r.fulfill({ contentType: 'text/html', body: STAGE }) : r.fulfill({ path: path.join(dir, f) }); });
  await pg.goto('http://studio.film/stage.html'); await pg.waitForFunction(() => [...document.images].every((i) => i.complete && i.naturalWidth)); await pg.evaluate(() => Promise.all([...document.images].map((i) => i.decode())));
  const shots = []; let n = 0;
  const shot = async (z, m, dur) => { const f = path.join(frames, 'f' + String(++n).padStart(4, '0') + '.png'); await pg.evaluate(([vv, zz, mm]) => window.draw(vv, zz, mm), [v, z, m]); await pg.screenshot({ path: f, scale: 'css' }); shots.push([f, dur]); };
  await shot(0, 0, T.wide);
  if (v[2] < W) for (let i = 1, k = Math.round(T.push * FPS); i <= k; i++) await shot(ease(i / k), 0, 1 / FPS);
  shots[shots.length - 1][1] += T.beat;
  for (let i = 1, k = Math.round(T.mark * FPS); i <= k; i++) await shot(1, i / k, 1 / FPS);
  shots[shots.length - 1][1] += T.hold; await pg.close();
  const total = shots.reduce((s, x) => s + x[1], 0), count = Math.round(total * FPS), lst = path.join(dir, 'frames.txt');
  fs.writeFileSync(lst, 'ffconcat version 1.0\n' + shots.map(([f, d]) => "file '" + f + "'\nduration " + d.toFixed(5) + '\n').join('') + "file '" + shots[shots.length - 1][0] + "'\n");
  fs.mkdirSync(path.dirname(out), { recursive: true }); const tmp = out.replace(/\.mp4$/, '.tmp.mp4');
  const r = spawnSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-vf', 'scale=' + W + ':' + H + ':flags=lanczos,fps=' + FPS + ',tpad=stop_mode=clone:stop=-1,trim=end_frame=' + count + ',format=yuv420p',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-colorspace', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', tmp], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error('ffmpeg could not write the clip: ' + (r.error ? r.error.message : r.stderr.slice(-300)));
  fs.renameSync(tmp, out); fs.copyFileSync(shots[shots.length - 1][0], path.join(dir, 'end.png')); return count / FPS;
}

/* A PDF: fetched once by the browser (so a site's cookies apply), drawn by pdf.js in a page of our own. Answers the same
   shape as locate(), so the rest does not care what kind of page it was. */
const PDF_PAGE = '<!doctype html><meta charset=utf-8><style>html,body{margin:0;background:#525659}#sheet{position:relative;margin:40px auto;background:#fff;box-shadow:0 4px 24px rgba(0,0,0,.45)}canvas{display:block;width:100%;height:100%}#m{position:absolute;background:#ffe45c;mix-blend-mode:multiply;display:none}</style><div id=sheet><canvas id=c></canvas><div id=m></div></div>'
  + '<script type=module>import * as pdfjs from "/pdfjs/build/pdf.mjs";pdfjs.GlobalWorkerOptions.workerSrc="/pdfjs/build/pdf.worker.mjs";'
  + 'const tight=(s)=>s.replace(/[\\u2018\\u2019]/g,"\'").replace(/[\\u201c\\u201d]/g,\'"\').replace(/\\s+/g,"").toLowerCase();'
  + 'window.show=async(words,pageNo)=>{const doc=await pdfjs.getDocument({url:"/doc.pdf",cMapUrl:"/pdfjs/cmaps/",cMapPacked:true,standardFontDataUrl:"/pdfjs/standard_fonts/"}).promise;let hit=null;const want=tight(words||"");'
  + 'if(want)for(let p=pageNo||1;p<=(pageNo||doc.numPages)&&!hit;p++){const items=(await (await doc.getPage(p)).getTextContent()).items.filter((i)=>i.str);let all="";const span=[];for(const it of items){const t=tight(it.str);span.push([all.length,all.length+t.length]);all+=t;}const at=all.indexOf(want);if(at>=0)hit={p,items,span,at,end:at+want.length};}'
  + 'if(want&&!hit&&!pageNo)return{found:false,chars:doc.numPages,start:doc.numPages+" pages, none with these words"};const no=hit?hit.p:(pageNo||1),page=await doc.getPage(no),base=page.getViewport({scale:1}),k=1180/base.width,vp=page.getViewport({scale:k});'
  + 'const sheet=document.getElementById("sheet"),c=document.getElementById("c");sheet.style.width=vp.width+"px";sheet.style.height=vp.height+"px";c.width=Math.round(vp.width*2);c.height=Math.round(vp.height*2);await page.render({canvasContext:c.getContext("2d"),viewport:page.getViewport({scale:k*2})}).promise;'
  + 'const title=((await doc.getMetadata().catch(()=>({}))).info||{}).Title||"";const s=sheet.getBoundingClientRect();if(!hit){scrollTo(0,0);return{found:true,hl:null,block:null,title,page:no,pages:doc.numPages};}'
  + 'let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;hit.items.forEach((it,i)=>{const [a,b]=hit.span[i];if(b<=hit.at||a>=hit.end||b===a)return;const f0=Math.max(0,hit.at-a)/(b-a),f1=Math.min(b-a,hit.end-a)/(b-a),tx=it.transform,h=it.height||Math.abs(tx[3]);'
  + 'const r=vp.convertToViewportRectangle([tx[4]+it.width*f0,tx[5]-h*0.22,tx[4]+it.width*f1,tx[5]+h*0.95]);x0=Math.min(x0,r[0],r[2]);x1=Math.max(x1,r[0],r[2]);y0=Math.min(y0,r[1],r[3]);y1=Math.max(y1,r[1],r[3]);});'
  + 'const m=document.getElementById("m");m.style.left=x0-3+"px";m.style.top=y0-2+"px";m.style.width=x1-x0+6+"px";m.style.height=y1-y0+4+"px";scrollTo(0,s.top+scrollY+(y0+y1)/2-innerHeight/2);const q=sheet.getBoundingClientRect();'
  + 'return{found:true,hl:[q.left+x0-3,q.top+y0-2,x1-x0+6,y1-y0+4],block:[q.left,q.top+y0-200,q.width,y1-y0+400],tag:"PDF",title,page:no,pages:doc.numPages};};window.mark=()=>{document.getElementById("m").style.display="block";};</script>';
const pdfjsDir = () => path.dirname(require.resolve('pdfjs-dist/package.json', { paths: [HOME, __dirname] }));
async function pdfRoutes(page, bytes) {
  const dir = pdfjsDir();
  await page.route('http://studio.film/**', (r) => { const f = new URL(r.request().url()).pathname; return f === '/pdf.html' ? r.fulfill({ contentType: 'text/html', body: PDF_PAGE }) : f === '/doc.pdf' ? r.fulfill({ contentType: 'application/pdf', body: bytes })
    : f.startsWith('/pdfjs/') && fs.existsSync(path.join(dir, f.slice(7))) ? r.fulfill({ path: path.join(dir, f.slice(7)), contentType: f.endsWith('.mjs') ? 'text/javascript' : undefined }) : r.fulfill({ status: 404, body: '' }); });
}

(async () => {
  let chromium; try { ({ chromium } = require('playwright')); } catch (e) { console.error('Playwright is not installed: run "npm install" in ' + HOME); process.exit(3); }
  const all = lines(), only = arg('only', ''), todo = only ? all.filter((l) => only.split(',').includes(l.id)) : all;
  if (!all.length) { console.error('This project has no lines with a "browser:" frame in lines.json.'); process.exit(1); }
  if (only && todo.length !== only.split(',').length) { console.error('--only names a line that is not a browser line. Browser lines: ' + all.map((l) => l.id).join(' ')); process.exit(1); }
  for (const l of todo) if (!/^https?:\/\//.test(l.url || '')) { console.error(l.id + ' has no "url" (an http or https address) in lines.json.'); process.exit(1); }
  fs.mkdirSync(profile, { recursive: true }); const open = has('open'), visible = open || has('show');
  const launch = (extra) => chromium.launchPersistentContext(profile, Object.assign({ headless: !visible, viewport: open ? null : { width: W, height: H }, deviceScaleFactor: open ? undefined : 2 }, extra));
  let ctx; try { ctx = await launch({ channel: 'chromium' }); } catch (e1) { try { ctx = await launch({}); } catch (e) {          // the full browser first: hidden and visible runs then share one profile format
    if (/Executable doesn't exist|playwright install/.test(e.message)) { console.error('The browser Playwright drives is not installed: run "npx playwright install chromium" in ' + HOME); process.exit(3); }
    throw e; } }
  if (open) {
    const urls = [...new Set(todo.map((l) => l.url))]; console.log('Opened ' + urls.length + ' pages in the filming browser. Sign in or tidy up as needed, then close the window: the profile is kept for filming.');
    const first = ctx.pages()[0] || await ctx.newPage(); await first.goto(urls[0]).catch(() => {}); for (const u of urls.slice(1)) { const p = await ctx.newPage(); await p.goto(u).catch(() => {}); }
    await new Promise((r) => ctx.on('close', r)); console.log('Window closed. Profile kept at ' + profile); return;
  }
  const reportFile = path.join(editDir, 'browser.json'), report = fs.existsSync(reportFile) ? JSON.parse(fs.readFileSync(reportFile, 'utf8')) : { lines: {} }, bad = [];
  const page = ctx.pages()[0] || await ctx.newPage(); let cur = '', pdf = false;
  for (const l of todo) {
    const dir = path.join(work, l.id), row = { cue: l.frame.slice(8), url: l.url, highlight: l.highlight || '', found: false }; fs.mkdirSync(dir, { recursive: true });
    try {
      if (cur !== l.url) {
        const res = await page.request.get(l.url, { timeout: 45000, maxRedirects: 5 }).catch(() => null), type = res ? (res.headers()['content-type'] || '') : '';
        pdf = /application\/pdf/.test(type) || (!res && /\.pdf($|\?)/i.test(l.url));
        if (pdf) { if (!res || !res.ok()) throw new Error('the PDF could not be fetched' + (res ? ' (HTTP ' + res.status() + ')' : '')); await page.unroute('http://studio.film/**').catch(() => {}); await pdfRoutes(page, await res.body()); }
        else { const r = await page.goto(l.url, { waitUntil: 'load', timeout: 45000 }); if (r && r.status() >= 400) throw new Error('the page answered HTTP ' + r.status()); await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {}); }
        cur = l.url;
      }
      let f;
      if (pdf) { await page.goto('http://studio.film/pdf.html'); await page.waitForFunction(() => window.show); f = await page.evaluate(([w, p]) => window.show(w, p), [l.highlight || '', l.page || 0]); }
      else {
        await page.evaluate(() => { if (window.CSS && CSS.highlights) CSS.highlights.clear(); }); const host = new URL(page.url()).hostname.replace(/^www\./, ''), rules = (SITES[host] || []).concat(l.hide || []);
        await page.addStyleTag({ content: BASE_CSS + (SITE_CSS[host] || '') }).catch(() => {});
        for (let tries = 0; tries < 6; tries++) { f = await page.evaluate(locate, [l.highlight || '', l.focus || '', false]); if (f.found) break; await sleep(1500); }      // pages that fill in late (X) get nine seconds
        row.hidden = await page.evaluate(tidy, [rules]);
        if (f.found) { await sleep(1300); await page.evaluate(() => document.fonts.ready); await page.evaluate(tidy, [rules]); f = await page.evaluate(locate, [l.highlight || '', l.focus || '', false]); await sleep(400); f = await page.evaluate(locate, [l.highlight || '', l.focus || '', false]); }
      }
      Object.assign(row, { title: f.title || '', page: f.page, final_url: pdf ? l.url : page.url() });
      if (!f.found) { row.problem = 'the words are not on the page' + (f.start ? ' (it starts: "' + f.start.replace(/\s+/g, ' ').slice(0, 90) + '")' : ''); throw new Error(row.problem); }
      await page.screenshot({ path: path.join(dir, 'a.png') });
      if (pdf) await page.evaluate(() => window.mark()); else await page.evaluate(locate, [l.highlight || '', l.focus || '', true]);
      await page.screenshot({ path: path.join(dir, 'b.png') });
      const v = view(f), secs = await clip(ctx, dir, v, path.join(clips, l.id + '.mp4'));
      Object.assign(row, { found: true, said: f.said, view: v, block: f.tag, seconds: secs, filmed: Date.now() / 1000 });
      console.log(l.id.padEnd(8) + row.cue.padEnd(18) + secs.toFixed(2) + ' s  view ' + v[2] + ' wide' + (pdf ? '  PDF page ' + f.page + ' of ' + f.pages : '') + '  ' + (f.title || '').slice(0, 50));
    } catch (e) { row.problem = row.problem || e.message.split('\n')[0]; bad.push(l.id); cur = ''; console.log(l.id.padEnd(8) + row.cue.padEnd(18) + 'NOT FILMED: ' + row.problem); }
    report.lines[l.id] = row; fs.mkdirSync(editDir, { recursive: true }); fs.writeFileSync(reportFile, JSON.stringify(report, null, 1) + '\n');
  }
  await ctx.close();
  console.log((todo.length - bad.length) + ' of ' + todo.length + ' browser lines filmed into ' + clips);
  if (bad.length) { console.error('Not filmed: ' + bad.join(' ') + '. Fix the "url" or "highlight" of those lines in lines.json (the highlight must be words that are on the page), or sign in with --open.'); process.exit(1); }
})().catch((e) => { console.error(e.message || e); process.exit(1); });
