#!/usr/bin/env python3
"""Builds the animated graphics pages and their cue sheet from the edit plan.

Every animated element carries data-cue (a name) and data-fx (how it arrives). The cue
sheet says, for each name, which script line it belongs to and how many seconds into
that line it starts, taken from where the words fall in the recorded take.
"""
import contextlib, importlib.util, io, json, os, sys

sys.path.insert(0, os.environ.get('STUDIO_HOME') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
from studiolib import project

HERE = project.current().edit                     # plan.json in, cues.json and anim/*.html out (run through "studio graphics")
OUT = os.path.join(HERE, 'anim'); os.makedirs(OUT, exist_ok=True)
spec = importlib.util.spec_from_file_location('fb', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frames_build.py'))
fb = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(fb)   # shared look: CSS, terminal window, tags, code lines
tag, term, CODE, RET = fb.tag, fb.term, fb.CODE, fb.RET

plan = {q['id']: q for q in json.load(open(os.path.join(HERE, 'plan.json')))}
CUES, PAGES = {}, {}
LEAD = 0.18   # things land a touch before the word that names them


def at(line, phrase=None, occ=1, shift=0.0):
    """Seconds into `line` where `phrase` starts (the occ-th time), minus a small lead."""
    q = plan[line]
    if phrase is None: return max(0.0, shift)
    want = phrase.lower().split(); words = [w[0].split('(')[0] for w in q['words']]; seen = 0
    for i in range(len(words) - len(want) + 1):
        if words[i:i + len(want)] == want:
            seen += 1
            if seen == occ: return max(0.0, q['words'][i][1] - LEAD + shift)
    raise SystemExit('cue phrase not found in %s: %r' % (line, phrase))


def cue(name, line, phrase=None, occ=1, shift=0.0, dur=None):
    CUES[name] = dict(line=line, t=round(at(line, phrase, occ, shift), 3))
    if dur: CUES[name]['dur'] = dur


def c(name, fx='fade', **kw):
    return ' data-cue="%s" data-fx="%s"%s' % (name, fx, ''.join(' data-%s="%s"' % kv for kv in kw.items()))


ENGINE = """
<script>
(() => {
  const DUR = { fade: 0.4, show: 0.3, pop: 0.35, wipe: 0.9, type: 2, expand: 0.5, on: 0.001 };
  const ease = (p) => 1 - Math.pow(1 - p, 3);
  let CUES = {}, LINES = [], els = [];
  window.setup = (cues, lines) => {
    CUES = cues; LINES = lines; els = [...document.querySelectorAll('[data-cue]')];
    for (const el of els) {
      if (el.dataset.fx === 'type') { el._text = el.textContent; }
      if (el.dataset.fx === 'expand') { el.style.overflow = 'hidden'; el._h = el.scrollHeight; }
    }
    return els.map((e) => e.dataset.cue).filter((n) => !CUES[n]);
  };
  window.activeEnd = (line) => Math.max(0, ...els.map((el) => { const cu = CUES[el.dataset.cue]; if (!cu || cu.line !== line) return 0;
    return cu.t + (+(el.dataset.delay) || 0) + (+(el.dataset.dur || cu.dur || DUR[el.dataset.fx])); }));
  window.seek = (line, t) => {
    const li = LINES.indexOf(line);
    for (const el of els) {
      const cu = CUES[el.dataset.cue], fx = el.dataset.fx; if (!cu) continue;
      const ci = LINES.indexOf(cu.line), dur = +(el.dataset.dur || cu.dur || DUR[fx]), t0 = cu.t + (+(el.dataset.delay) || 0);
      const p = ci < li ? 1 : ci > li ? 0 : Math.max(0, Math.min(1, (t - t0) / dur));
      if (fx === 'fade') { el.style.opacity = ease(p); el.style.transform = 'translateY(' + (1 - ease(p)) * 16 + 'px)'; }
      else if (fx === 'show') { el.style.opacity = p; }
      else if (fx === 'pop') { el.style.opacity = ease(p); el.style.transform = 'scale(' + (0.94 + 0.06 * ease(p)) + ')'; }
      else if (fx === 'wipe') { el.style.opacity = p > 0 ? 1 : 0; el.style.clipPath = 'inset(-8px ' + (1 - p) * 100 + '% -8px -8px)'; }
      else if (fx === 'type') { el.textContent = el._text.slice(0, Math.round(p * el._text.length)); }
      else if (fx === 'expand') { el.style.height = ease(p) * el._h + 'px'; el.style.opacity = p; el.style.marginTop = p > 0 ? '' : '0'; el.style.marginBottom = p > 0 ? '' : '0'; el.style.paddingTop = p > 0 ? '' : '0'; el.style.paddingBottom = p > 0 ? '' : '0'; el.style.borderWidth = p > 0 ? '' : '0'; }
      else if (fx === 'on') { el.classList.toggle(el.dataset.cls || 'on', p > 0); }
    }
  };
})();
</script>
"""


def page(name, lines, body, css=''):
    html = "<!DOCTYPE html><html><head><meta charset='utf-8'><style>%s%s</style></head><body>%s%s</body></html>" % (fb.CSS, css, body, ENGINE)
    open(os.path.join(OUT, name + '.html'), 'w').write(html)
    PAGES[name] = lines


# ================================================================ Graphic 1: one call at a time, or one piece of code
L1, L2, L3 = 'b02-p1', 'b02-p2', 'b02-p3'
css = """
.colhead{font:600 58px/1 "Inter Display","Inter";letter-spacing:-.02em}
.call{display:flex;align-items:center;height:92px;padding:0 30px;border:1.5px solid var(--line);border-radius:16px;background:var(--panel);font:500 36px/1 "Inter"}
.call .tag{margin-right:26px}
.read{display:flex;align-items:center;gap:16px;height:70px;padding-left:34px;font:400 31px/1 "Inter";color:var(--dim)}
.foot{font:500 38px/1 "Inter"} .foot b{font-weight:700}
.big{border:2px solid var(--amber);border-radius:22px;background:rgba(242,184,75,.06);padding:26px 28px 30px}
.big .hd{display:flex;align-items:center;font:600 34px/1 "Inter";margin-bottom:24px}
.big .call{background:var(--bg);margin-top:14px;height:84px}
"""
rows = [('Bash', 'find the file'), ('Edit', 'change 3 to 5'), ('Bash', 'run the tests')]
left = ''.join('<div class="call"%s>%s%s</div><div class="read"%s>%s Claude reads the result</div>' % (c('call%d' % i), tag(k), t, c('read%d' % i), RET) for i, (k, t) in enumerate(rows, 1))
right = '<div class="big"%s><div class="hd">%sOne piece of JavaScript</div>%s</div><div class="read" style="color:var(--text)"%s>%s Claude reads what the code returns</div>' % (
    c('big', 'pop'), tag('Code'), ''.join('<div class="call"%s>%s%s</div>' % (c('bcall%d' % i), tag(k), t) for i, (k, t) in enumerate(rows, 1)), c('readR'), RET)
body = """
<div class="abs eyebrow" style="left:100px;top:104px"%s>Same task: raise a retry limit</div>
<div class="abs" style="left:960px;top:190px;width:1.5px;height:770px;background:var(--line)"%s></div>
<div class="abs" style="left:100px;top:190px;width:780px"><div class="colhead"%s>Without Code Mode</div><div style="margin-top:50px">%s</div></div>
<div class="abs" style="left:1040px;top:190px;width:780px"><div class="colhead accent"%s>With Code Mode</div><div style="margin-top:50px">%s</div></div>
<div class="abs foot dim" style="left:100px;top:900px"%s>3 tool calls &middot; Claude reads <b style="color:var(--text)">3 results</b></div>
<div class="abs foot dim" style="left:1040px;top:900px"%s>3 tool calls &middot; Claude reads <b class="accent">1 result</b></div>
""" % (c('eyebrow'), c('divider', 'show'), c('leftHead'), left, c('rightHead'), right, c('footL'), c('footR'))
page('g1', [L1, L2, L3], body, css)
cue('eyebrow', L1, shift=0.05); cue('leftHead', L1, shift=0.15); cue('divider', L1, shift=0.3)
cue('call1', L1, 'claude asks'); cue('read1', L1, 'reads the result')
cue('call2', L2, 'then the edit'); cue('read2', L2, 'then the edit', shift=0.45)
cue('call3', L2, 'then the tests'); cue('read3', L2, 'then the tests', shift=0.45)
cue('footL', L2, 'three tool calls')
cue('rightHead', L3, 'with code mode'); cue('big', L3, 'claude writes')
for i in (1, 2, 3): cue('bcall%d' % i, L3, 'makes all three', shift=0.2 * (i - 1))
cue('readR', L3, 'runs that code'); cue('footR', L3, 'in your session')

# ================================================================ Graphic 2: what the code looks like
L1, L2, L3 = 'b03-p2', 'b03-p3', 'b03-p4'
css = """
.code{position:absolute;left:100px;top:300px;width:1720px;padding:40px 0;border:1.5px solid var(--line);border-radius:22px;background:var(--panel)}
.cl{display:flex;align-items:center;height:66px;font:400 36px/1 "JBM";white-space:pre}
.cl .gut{flex:none;width:120px;display:flex;align-items:center;justify-content:center;position:relative;height:66px}
.cl .rail{position:absolute;left:0;top:0;bottom:0;width:8px}
.cl .src{display:inline-block}
.leg{position:absolute;top:690px;width:520px}
.leg h3{margin:0;display:flex;align-items:center;gap:20px;font:600 42px/1 "Inter Display","Inter";letter-spacing:-.01em}
.leg p{margin:22px 0 0;font:400 33px/1.36 "Inter";color:var(--dim)}
.s.hl{background:rgba(242,184,75,.25);border-radius:6px;box-shadow:0 0 0 6px rgba(242,184,75,.25)}
"""
rails = ['var(--accent)', 'var(--accent)', 'var(--violet)', 'var(--green)']
badges = {0: ('1', 'var(--accent)'), 2: ('2', 'var(--violet)'), 3: ('3', 'var(--green)')}
code = list(CODE)
code[2] = code[2].replace('<span class="s">"maxAttempts: 3"</span>', '<span class="s"%s>"maxAttempts: 3"</span>' % c('hl3', 'on', cls='hl')).replace(
    '<span class="s">"maxAttempts: 5"</span>', '<span class="s"%s>"maxAttempts: 5"</span>' % c('hl5', 'on', cls='hl'))
lines_html = ''
for i, src in enumerate(code):
    b = badges.get(i)
    bh = '<span class="badge" style="background:%s"%s>%s</span>' % (b[1], c('badge%d' % (i + 1), 'pop'), b[0]) if b else ''
    lines_html += '<div class="cl"><div class="gut"><span class="rail" style="background:%s"%s></span>%s</div><div class="src"%s>%s</div></div>' % (
        rails[i], c('rail%d' % (i + 1), 'show'), bh, c('code%d' % (i + 1), 'wipe'), src)
legs = [('1', 'var(--accent)', 'Find the file', 'Search with rg, then take the first match.', 100),
        ('2', 'var(--violet)', 'Edit it', 'The search result goes straight into the edit.', 700),
        ('3', 'var(--green)', 'Test and return', "The last line returns the file's path and the test output to Claude.", 1300)]
legend = ''.join('<div class="leg" style="left:%dpx"%s><h3><span class="badge" style="background:%s">%s</span>%s</h3><p>%s</p></div>' % (x, c('leg' + n), col, n, h, p) for n, col, h, p, x in legs)
body = """
<div class="abs eyebrow" style="left:100px;top:116px"%s>What Claude writes</div>
<div class="abs title" style="left:100px;top:160px"%s>One piece of code, three tool calls</div>
<div class="code"%s>%s</div>%s
""" % (c('eyebrow2'), c('title2'), c('codecard', 'show'), lines_html, legend)
page('g2', [L1, L2, L3], body, css)
cue('eyebrow2', L1, shift=0.0); cue('title2', L1, shift=0.1); cue('codecard', L1, shift=0.15)
cue('code1', L1, 'the first line', shift=0.15, dur=1.5); cue('rail1', L1, 'the first line', shift=0.15); cue('badge1', L1, 'the first line', shift=0.15)
cue('code2', L1, 'the second', dur=1.1); cue('rail2', L1, 'the second'); cue('leg1', L1, 'to find')
cue('code3', L2, 'the third', dur=1.3); cue('rail3', L2, 'the third'); cue('badge3', L2, 'the third')
cue('hl3', L2, 'three to five'); cue('hl5', L2, 'five'); cue('leg2', L2, 'max attempts')
cue('code4', L3, 'the last line', dur=1.6); cue('rail4', L3, 'the last line'); cue('badge4', L3, 'the last line'); cue('leg3', L3, 'returns two things')

# ================================================================ Graphic 3a: the conversation view
L1 = 'b04-p2'
css = ".out.add,.out.del{margin-left:140px;padding-left:0;width:1000px}"
rows_html = """
<div class="ln"%s><span class="faint">&gt; </span>Raise the retry limit to 5</div>
<div class="gap"></div>
<div class="ln"%s>%srg -l "function retryPolicy" src</div>
<div class="ln out dim"%s>src/retryPolicy.ts</div>
<div class="gap"></div>
<div class="ln"%s>%ssrc/retryPolicy.ts</div>
<div class="ln out dim"%s>12      return {</div>
<div class="ln out del"%s>13 -      maxAttempts: 3,</div>
<div class="ln out add"%s>13 +      maxAttempts: 5,</div>
<div class="ln out dim"%s>14        backoffMs: 250,</div>
<div class="gap"></div>
<div class="ln"%s>%snpm test -- retryPolicy</div>
<div class="ln out green"%s>tests passed</div>
""" % (c('a_prompt'), c('a_rg'), tag('Bash'), c('a_rgout'), c('a_edit'), tag('Edit'), c('a_d1', 'show'), c('a_d2', 'show'), c('a_d3', 'show'), c('a_d4', 'show'),
       c('a_test'), tag('Bash'), c('a_testout'))
body = term(100, 84, 1720, 740, 'retry-service', rows_html).replace('class="term"', 'class="term"' + c('a_term', 'show'), 1) + """
<div class="abs" style="left:100px;top:880px;font:600 52px/1.15 'Inter Display','Inter';letter-spacing:-.015em"%s>
In the conversation you see the tool calls, <span class="accent">not the code</span>.</div>
""" % c('a_cap')
page('g3a', [L1], body, css)
cue('a_term', L1, shift=0.0); cue('a_prompt', L1, shift=0.25)
cue('a_cap', L1, "you don't see")
cue('a_rg', L1, 'you see the tool'); cue('a_rgout', L1, 'you see the tool', shift=0.3)
cue('a_edit', L1, 'tool calls', shift=0.25)
for i in range(1, 5): cue('a_d%d' % i, L1, 'like the diff', shift=0.12 * (i - 1))
cue('a_test', L1, 'for the edit', shift=0.2); cue('a_testout', L1, 'for the edit', shift=0.55)

# ================================================================ Graphic 3b: the transcript viewer
L1 = 'b04-p3'
css = """
.cblock{margin:8px 0 20px 140px;padding:18px 30px;border:1.5px solid rgba(242,184,75,.55);border-radius:14px;background:rgba(242,184,75,.06);font:400 29px/50px "JBM";white-space:pre;width:1400px}
.key{font-family:"Inter";font-weight:600}
.key.down{background:#2C3443;border-color:#6CB6FF;transform:translateY(3px);border-bottom-width:2px}
.car{display:flex}.car .d{display:none}.car.open .d{display:block}.car.open .r{display:none}
"""
rows_html = """
<div class="ln"%s>%s<span class="amber car"%s><span class="r">%s</span><span class="d">%s</span></span></div>
<div class="cblock"%s>%s</div>
<div class="ln"%s>%srg -l "function retryPolicy" src</div>
<div class="ln"%s>%ssrc/retryPolicy.ts</div>
<div class="ln"%s>%snpm test -- retryPolicy</div>
""" % (c('b_code'), tag('Code'), c('b_open', 'on', cls='open'), fb.CARET_R, fb.CARET_D, c('b_block', 'expand'), '\n'.join(CODE),
       c('b_r1'), tag('Bash'), c('b_r2'), tag('Edit'), c('b_r3'), tag('Bash'))
body = """
<div class="abs" style="left:100px;top:52px;display:flex;align-items:center;gap:18px">
  <span class="key"%s%s>Ctrl</span><span class="dim" style="font:500 36px 'Inter'"%s>+</span><span class="key"%s%s>O</span>
  <span style="font:600 46px/1 'Inter Display','Inter';letter-spacing:-.015em;margin-left:24px"%s>opens the transcript viewer</span>
</div>
""" % (c('b_keys', 'pop'), '', c('b_plus', 'show'), c('b_keys2', 'pop'), '', c('b_label')) + term(100, 168, 1720, 690, 'retry-service &middot; transcript', rows_html).replace(
    'class="term"', 'class="term"' + c('b_term', 'show'), 1) + """
<div class="abs" style="left:100px;top:900px;width:1720px;font:400 38px/1.35 'Inter';color:var(--dim)"%s>
Each piece of code is a collapsed <span class="amber" style="font-weight:600">Code</span> row. Expand one to read the JavaScript.</div>
""" % c('b_cap')
page('g3b', [L1], body, css)
cue('b_keys', L1, 'press control'); cue('b_plus', L1, 'press control', shift=0.1); cue('b_keys2', L1, 'control o', shift=0.3)
cue('b_label', L1, 'that opens'); cue('b_term', L1, 'that opens', shift=0.15)
cue('b_code', L1, 'each piece'); cue('b_r1', L1, 'each piece', shift=0.15); cue('b_r2', L1, 'each piece', shift=0.3); cue('b_r3', L1, 'each piece', shift=0.45)
cue('b_cap', L1, 'collapsed code row'); cue('b_open', L1, 'expand it'); cue('b_block', L1, 'expand it')

# ================================================================ Graphic 4: turn it on (three pages)
STEP = fb.STEP_CSS + ".st2{position:absolute;left:100px;top:104px;width:1720px}"
# --- 4a: launch command
L1 = 'b06-p2'
rows_html = """
<div class="ln"><span class="faint">$ </span>claude --version</div>
<div class="ln dim">2.1.323 (Claude Code)<span class="pill">needs v2.1.323 or later</span></div>
<div class="gap"></div>
<div class="ln"%s><span class="faint">$ </span><span%s><span class="accent">CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1</span> claude</span><span class="cur"%s></span></div>
""" % (c('c_promptline', 'show'), c('c_cmd', 'wipe') + ' style="display:inline-block"', c('c_cur', 'show', dur='0.1'))
body = '<div%s>%s</div>' % (c('c_steps', 'show'), fb.steps([0, 1])) + term(100, 226, 1720, 470, 'zsh', rows_html).replace('class="term"', 'class="term t44"' + c('c_term', 'show'), 1) + """
<div class="note" style="top:760px"%s>Set the variable in your <b>shell</b> to try Code Mode.</div>
<div class="note" style="top:811px"%s>Put it in your <b>user settings</b> to turn it on for every new session.</div>
""" % (c('c_note1'), c('c_note2'))
page('g4a', [L1], body, STEP)
cue('c_steps', L1, shift=0.0); cue('c_term', L1, shift=0.1); cue('c_promptline', L1, 'with one environment')
cue('c_cmd', L1, 'claude code experimental', dur=1.9); cue('c_cur', L1, 'claude code experimental', shift=1.9); cue('c_note1', L1, 'set it in your shell'); cue('c_note2', L1, 'put it in')
# --- 4b: confirm
L1 = 'b06-p3'
css = STEP + """
.dlg{margin:6px auto 0;width:1180px;border:1.5px solid #465063;border-radius:16px;padding:44px 50px;background:var(--panel2)}
.opt{display:flex;align-items:center;gap:22px;height:84px;padding:0 26px;border-radius:12px;font:500 40px/1 "JBM";margin-top:14px;border:1.5px solid transparent}
.opt.sel{background:rgba(108,182,255,.14);color:var(--accent);border-color:rgba(108,182,255,.6)}
"""
rows_html = """
<div class="dlg"%s>
  <div><span class="sk" style="width:620px"></span></div>
  <div style="margin-top:20px"><span class="sk" style="width:440px"></span></div>
  <div class="opt" style="margin-top:44px"%s>%s Yes, turn on Code Mode</div>
  <div class="opt"><span style="width:26px"></span><span class="sk" style="width:330px;height:26px"></span></div>
</div>
""" % (c('d_dlg', 'pop'), c('d_sel', 'on', cls='sel'), fb.CARET_R)
body = '<div%s>%s</div>' % (c('d_steps', 'show'), fb.steps([2])) + term(100, 226, 1720, 560, 'claude', rows_html).replace('class="term"', 'class="term"' + c('d_term', 'show'), 1) + """
<div class="note" style="top:836px"%s>Claude Code asks <b>before your first Code Mode session</b>, then restarts.</div>
""" % c('d_note')
page('g4b', [L1], body, css)
cue('d_steps', L1, shift=0.0); cue('d_term', L1, shift=0.1); cue('d_dlg', L1, 'asks you'); cue('d_note', L1, 'asks you', shift=0.4); cue('d_sel', L1, 'yes turn on')
# --- 4c: status line, then the sample prompt
L1, L2 = 'b06-p4', 'b06-p5'
css = STEP + """
.status{display:inline-block;padding:10px 20px;border-radius:10px;border:1.5px solid transparent;font:400 31px/1.3 "JBM";white-space:nowrap}
.status.lit{background:rgba(108,182,255,.13);border-color:rgba(108,182,255,.55)}
.prompt{margin-top:60px;border:1.5px solid #465063;border-radius:16px;padding:34px 40px;font:400 40px/1.5 "JBM";white-space:normal;display:flex;gap:22px;min-height:190px}
"""
rows_html = """
<div class="status"%s><span%s style="display:inline-block"><span class="accent">Code Mode (experimental) is on</span> &middot; this session can be resumed only with Code Mode on</span></div>
<div class="prompt"%s><span class="faint">&gt;</span><span><span%s>Read every Markdown file in this project and list the links that point to local files that don't exist.</span><span class="cur"></span></span></div>
""" % (c('e_lit', 'on', cls='lit'), c('e_status', 'wipe'), c('e_box'), c('e_type', 'type'))
body = '<div%s>%s</div><div class="st2"%s>%s</div>' % (c('e_steps', 'show'), fb.steps([2]), c('e_steps4', 'show'),
       fb.steps([3]).replace('class="steps"', 'class="steps" style="left:0;top:0;background:var(--bg)"')) + term(100, 226, 1720, 540, 'claude', rows_html).replace(
       'class="term"', 'class="term"' + c('e_term', 'show'), 1) + """
<div class="note" style="top:820px"%s>That line near the top of the session means <b>Code Mode is running</b>.</div>
<div class="note" style="top:871px"%s>Then give Claude a task that takes many tool calls.</div>
""" % (c('e_note1'), c('e_note2'))
page('g4c', [L1, L2], body, css)
cue('e_steps', L1, shift=0.0); cue('e_term', L1, shift=0.1); cue('e_status', L1, 'near the top', dur=1.1); cue('e_lit', L1, 'code mode experimental'); cue('e_note1', L1, 'that says')
cue('e_steps4', L2, shift=0.1); cue('e_note2', L2, 'a task'); cue('e_box', L2, 'the docs suggest')
q = plan[L2]; t_read = at(L2, 'read every'); cue('e_type', L2, 'read every', dur=round(max(2.0, q['words'][-1][2] - t_read - 0.35), 2))

# ================================================================ Graphic 5: permissions
L1, L2, L3 = 'b08-p3', 'b08-p4', 'b08-p5'
css = """
.box{position:absolute;border:1.5px solid var(--line);border-radius:18px;background:var(--panel);padding:28px 32px}
.box .h{font:600 25px/1 "Inter";letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}
.box .b{font:500 38px/1.22 "Inter";margin-top:16px}
.lane{position:absolute;font:600 40px/1 "Inter Display","Inter";letter-spacing:-.01em}
.strong{border:2px solid var(--accent);background:rgba(108,182,255,.1)}
.band{position:absolute;left:100px;width:1720px;border-radius:18px;padding:26px 36px;font:500 36px/1.3 "Inter";border:1.5px solid rgba(86,200,145,.6);background:rgba(86,200,145,.08)}
.band.lit{background:rgba(86,200,145,.2);border-color:rgba(86,200,145,1)}
"""
P = 'stroke="#6B7586" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round" marker-end="url(#a)"'
arrows = ('<svg class="abs" style="left:0;top:0" width="1920" height="1080"><defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
          '<path d="M0 0L10 5L0 10z" fill="#6B7586"/></marker></defs>'
          '<path d="M440 519H510V377H574" %s%s/><path d="M440 519H510V661H574" %s%s/><path d="M1120 377H1194" %s%s/><path d="M1120 661H1194" %s%s/></svg>') % (
          P, c('p_arrA', 'show'), P, c('p_arrB', 'show'), P, c('p_arrA2', 'show'), P, c('p_arrB2', 'show'))
body = """
<div class="abs eyebrow" style="left:100px;top:70px"%s>Permissions</div>
<div class="abs title" style="left:100px;top:110px"%s>What gets checked, and when</div>
%s
<div class="box" style="left:100px;top:394px;width:340px;height:250px;border-color:rgba(242,184,75,.7);background:rgba(242,184,75,.06)"%s>
  <div class="mono amber" style="font:700 52px/1 'JBM'">{ }</div><div class="b" style="margin-top:20px">A piece of code Claude writes</div></div>
<div class="lane accent" style="left:580px;top:232px"%s>Auto mode</div>
<div class="box strong" style="left:580px;top:286px;width:540px;height:182px"%s><div class="h">Before it runs</div><div class="b">The classifier reviews the code, once</div></div>
<div class="box" style="left:1200px;top:286px;width:620px;height:182px"%s><div class="h">Each tool call</div><div class="b dim">No classifier review<br>per call</div></div>
<div class="lane" style="left:580px;top:516px"%s>Other permission modes</div>
<div class="box" style="left:580px;top:570px;width:540px;height:182px"%s><div class="h">Before it runs</div><div class="b dim">The code starts<br>without a review</div></div>
<div class="box" style="left:1200px;top:570px;width:620px;height:182px"%s><div class="h">Each tool call</div><div class="b">You're prompted, as usual<br>for that mode</div></div>
<div%s><div class="band" style="top:800px"%s><span class="green" style="font-weight:700">In every mode:</span> each tool call still goes through your deny and ask rules
  and your PreToolUse hooks, under its usual name, such as <span class="mono" style="font-size:33px">Bash</span>.</div></div>
<div class="abs amber" style="left:100px;top:976px;width:1720px;font:500 32px/1.3 'Inter'"%s>
  Auto mode's classifier can't see values computed at run time, such as a path taken from search output.</div>
""" % (c('p_eyebrow'), c('p_title'), arrows, c('p_code', 'pop'), c('p_laneA'), c('p_A2', 'pop'), c('p_A3'), c('p_laneB'), c('p_B2'), c('p_B3'),
       c('p_band', 'show'), c('p_bandlit', 'on', cls='lit'), c('p_note'))
page('g5', [L1, L2, L3], body, css)
cue('p_eyebrow', L1, shift=0.0); cue('p_title', L1, shift=0.1); cue('p_code', L1, shift=0.3); cue('p_band', L1, shift=0.45)
cue('p_laneA', L1, 'in auto mode'); cue('p_arrA', L1, 'in auto mode', shift=0.15); cue('p_A2', L1, 'the classifier reviews')
cue('p_arrA2', L1, "it doesn't review"); cue('p_A3', L1, "it doesn't review", shift=0.1)
cue('p_note', L2, "can't see"); cue('p_bandlit', L2, 'keep a rule')
cue('p_laneB', L3, 'in the other'); cue('p_arrB', L3, 'in the other', shift=0.15); cue('p_B2', L3, 'the code starts')
cue('p_arrB2', L3, "you're prompted"); cue('p_B3', L3, "you're prompted", shift=0.1)

# ================================================================ Graphic 6: long-running code
L1, L2 = 'b09-p2', 'b09-p3'
X0, X1 = 400, 1820; W = X1 - X0; ten = round(W * 10 / 120)
ticks = ''
for m, lab in [(0, '0'), (30, '30 min'), (60, '1 h'), (90, '1 h 30'), (120, '2 h')]:
    x = X0 + W * m / 120
    ticks += '<div class="abs" style="left:%dpx;top:300px;width:1.5px;height:560px;background:var(--line)"></div>' % x
    ticks += '<div class="abs dim" style="left:%dpx;top:880px;width:200px;margin-left:-100px;text-align:center;font:500 30px/1 Inter">%s</div>' % (x, lab)
body = """
<div class="abs eyebrow" style="left:100px;top:84px"%s>Long-running code</div>
<div class="abs title" style="left:100px;top:128px"%s>Wait for it, or let it run in the background</div>
<div%s>%s</div>
<div class="abs" style="left:100px;top:352px;font:600 46px/1 'Inter Display','Inter'"%s>Waiting</div>
<div class="abs" style="left:%dpx;top:336px;width:%dpx;height:80px;border-radius:12px;background:#D9DDE4"%s></div>
<div class="abs" style="left:%dpx;top:326px;width:5px;height:100px;border-radius:3px;background:var(--red)"%s></div>
<div class="abs" style="left:%dpx;top:352px;font:600 44px/1 'Inter';background:var(--bg);padding:0 18px"%s><span class="red">Stops after 10 minutes</span></div>
<div class="abs dim" style="left:%dpx;top:452px;font:400 33px/1.35 'Inter';background:var(--bg);padding:6px 18px 6px 0"%s>
  Claude answers when the code finishes.<br>The 10 minutes include time you spend at permission prompts.</div>
<div class="abs" style="left:100px;top:632px;font:600 46px/1 'Inter Display','Inter'"%s>Background</div>
<div class="abs" style="left:%dpx;top:616px;width:%dpx;height:80px;border-radius:12px;background:var(--accent);display:flex;align-items:center;justify-content:flex-end;
  padding-right:30px;font:700 44px/1 'Inter';color:var(--bg)"%s><span%s>Up to 2 hours</span></div>
<div class="abs dim" style="left:%dpx;top:732px;font:400 33px/1.35 'Inter';background:var(--bg);padding:6px 18px 6px 0"%s>
  Keep talking to Claude while it runs.<br>Start the session in <span class="mono" style="color:var(--text);font-size:30px">auto</span> or
  <span class="mono" style="color:var(--text);font-size:30px">bypassPermissions</span> mode.</div>
""" % (c('l_eyebrow'), c('l_title'), c('l_axis', 'show'), ticks, c('l_wait'), X0, ten, c('l_wbar', 'wipe'), X0 + ten + 6, c('l_stop', 'show'), X0 + ten + 30, c('l_stoptxt'),
       X0, c('l_wsub'), c('l_bg'), X0, W, c('l_bbar', 'wipe'), c('l_two', 'show'), X0, c('l_bsub'))
page('g6', [L1, L2], body)
cue('l_eyebrow', L1, shift=0.0); cue('l_title', L1, shift=0.1); cue('l_axis', L1, shift=0.3)
cue('l_wait', L1, 'waits for'); cue('l_wbar', L1, 'it answers', dur=0.7); cue('l_stop', L1, 'stops after'); cue('l_stoptxt', L1, 'stops after', shift=0.1); cue('l_wsub', L1, 'that includes')
cue('l_bg', L2, 'in the background'); cue('l_bbar', L2, 'you can keep', dur=2.6); cue('l_bsub', L2, 'you can keep', shift=0.4); cue('l_two', L2, 'up to two')

json.dump(dict(cues=CUES, pages=PAGES), open(os.path.join(HERE, 'cues.json'), 'w'), indent=1)
print('pages:', ', '.join('%s (%d lines)' % (k, len(v)) for k, v in PAGES.items()), '· cues:', len(CUES))
