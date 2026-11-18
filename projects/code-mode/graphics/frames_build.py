#!/usr/bin/env python3
"""Builds the 1920x1080 preview frames for the Code Mode video script."""
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.environ.get("STUDIO_HOME") or os.path.abspath(os.path.join(ROOT, "..", "..", ".."))      # the fonts come from the studio's node_modules
FONT = "file://" + STUDIO + "/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-%s-normal.woff2"
OUT = os.path.join(ROOT, "html")
os.makedirs(OUT, exist_ok=True)

CSS = """
@font-face{font-family:"JBM";font-weight:400;src:url("%s") format("woff2")}
@font-face{font-family:"JBM";font-weight:500;src:url("%s") format("woff2")}
@font-face{font-family:"JBM";font-weight:700;src:url("%s") format("woff2")}
:root{--bg:#0E1014;--panel:#12151B;--panel2:#191D25;--line:#2B313C;--text:#E9EBEF;--dim:#98A1B0;--faint:#5C6573;
--accent:#6CB6FF;--amber:#F2B84B;--green:#56C891;--red:#F27D7D;--violet:#B69CFF}
*{box-sizing:border-box}
html,body{margin:0}
body{width:1920px;height:1080px;background:var(--bg);color:var(--text);font-family:"Inter",sans-serif;overflow:hidden;position:relative}
.abs{position:absolute}
.eyebrow{font:600 26px/1 "Inter";letter-spacing:.14em;text-transform:uppercase;color:var(--dim)}
.title{font:600 68px/1.08 "Inter Display","Inter";letter-spacing:-.02em}
.mono{font-family:"JBM","DejaVu Sans Mono",monospace}
.dim{color:var(--dim)} .faint{color:var(--faint)} .accent{color:var(--accent)} .amber{color:var(--amber)}
.green{color:var(--green)} .red{color:var(--red)} .violet{color:var(--violet)}

/* terminal window */
.term{position:absolute;background:var(--panel);border:1.5px solid var(--line);border-radius:22px;overflow:hidden}
.term .bar{height:64px;display:flex;align-items:center;gap:12px;padding:0 28px;border-bottom:1.5px solid var(--line);background:#161A21}
.term .bar i{width:16px;height:16px;border-radius:50%%;background:#3A414E}
.term .bar span{margin-left:18px;font:500 24px "JBM";color:#7C8594}
.term .body{padding:38px 50px;font:400 32px/48px "JBM","DejaVu Sans Mono",monospace}
.ln{height:48px;white-space:pre;display:flex;align-items:center}
.gap{height:26px}
.tag{flex:none;width:112px;height:40px;margin-right:28px;border-radius:9px;border:1.5px solid currentColor;
  font:500 25px/37px "JBM";text-align:center}
.out{padding-left:140px}
.add{background:rgba(86,200,145,.15);color:#9BE8C2}
.del{background:rgba(242,125,125,.15);color:#F8B0B0}
.cur{display:inline-block;width:.58em;height:1.12em;background:var(--text);margin-left:6px;vertical-align:-.2em}
.sk{display:inline-block;height:22px;border-radius:6px;background:#2A303B}

/* code colours */
.k{color:var(--violet)} .s{color:#9BE8C2} .f{color:var(--accent)} .p{color:#7C8594}

.key{display:inline-block;font:600 34px/1 "JBM";padding:18px 24px;border-radius:12px;border:1.5px solid #465063;
  border-bottom-width:5px;background:var(--panel2)}
.badge{display:inline-flex;align-items:center;justify-content:center;width:48px;height:48px;border-radius:50%%;
  font:700 26px/1 "Inter";color:var(--bg)}
""" % (FONT % "400", FONT % "500", FONT % "700")

RET = '<svg width="34" height="34" viewBox="0 0 34 34" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M28 6v10a6 6 0 0 1-6 6H7"/><path d="M13 15l-7 7 7 7"/></svg>'
CHECK = '<svg width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="#56C891" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="M8 21l8 8 16-18"/></svg>'
CROSS = '<svg width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="#F27D7D" stroke-width="3.4" stroke-linecap="round"><path d="M10 10l20 20M30 10L10 30"/></svg>'
CARET_D = '<svg width="26" height="26" viewBox="0 0 26 26" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 9l8 8 8-8"/></svg>'
CARET_R = '<svg width="26" height="26" viewBox="0 0 26 26" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l8 8-8 8"/></svg>'


def page(name, body, extra_css=""):
    html = "<!DOCTYPE html><html><head><meta charset='utf-8'><style>%s%s</style></head><body>%s</body></html>" % (CSS, extra_css, body)
    with open(os.path.join(OUT, name + ".html"), "w") as fh:
        fh.write(html)


def term(x, y, w, h, title, body):
    return ('<div class="term" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"><div class="bar"><i></i><i></i><i></i>'
            '<span>%s</span></div><div class="body">%s</div></div>') % (x, y, w, h, title, body)


def tag(kind):
    col = {"Bash": "accent", "Edit": "violet", "Code": "amber"}[kind]
    return '<span class="tag %s">%s</span>' % (col, kind)


CODE = [
    '<span class="k">const</span> files = <span class="k">await</span> <span class="f">$</span><span class="s">`rg -l "function retryPolicy" src`</span>.<span class="f">text</span>();',
    '<span class="k">const</span> target = files.<span class="f">trim</span>().<span class="f">split</span>(<span class="s">"\\n"</span>)[0];',
    '<span class="k">await</span> <span class="f">edit</span>(target, <span class="s">"maxAttempts: 3"</span>, <span class="s">"maxAttempts: 5"</span>);',
    '({ edited: target, tests: <span class="f">$</span><span class="s">`npm test -- retryPolicy`</span>.<span class="f">nothrow</span>() });',
]

# ---------------------------------------------------------------- MG1
css = """
.colhead{font:600 58px/1 "Inter Display","Inter";letter-spacing:-.02em}
.call{display:flex;align-items:center;height:92px;padding:0 30px;border:1.5px solid var(--line);border-radius:16px;background:var(--panel);
  font:500 36px/1 "Inter"}
.call .tag{margin-right:26px}
.read{display:flex;align-items:center;gap:16px;height:70px;padding-left:34px;font:400 31px/1 "Inter";color:var(--dim)}
.foot{font:500 38px/1 "Inter"}
.foot b{font-weight:700}
.big{border:2px solid var(--amber);border-radius:22px;background:rgba(242,184,75,.06);padding:26px 28px 30px}
.big .hd{display:flex;align-items:center;font:600 34px/1 "Inter";margin-bottom:24px}
.big .call{background:var(--bg);margin-top:14px;height:84px}
"""
left = ""
for kind, txt in [("Bash", "find the file"), ("Edit", "change 3 to 5"), ("Bash", "run the tests")]:
    left += '<div class="call">%s%s</div><div class="read">%s Claude reads the result</div>' % (tag(kind), txt, RET)
right = '<div class="big"><div class="hd">%sOne piece of JavaScript</div>' % tag("Code")
for kind, txt in [("Bash", "find the file"), ("Edit", "change 3 to 5"), ("Bash", "run the tests")]:
    right += '<div class="call">%s%s</div>' % (tag(kind), txt)
right += '</div><div class="read" style="color:var(--text)">%s Claude reads what the code returns</div>' % RET
body = """
<div class="abs eyebrow" style="left:100px;top:104px">Same task: raise a retry limit</div>
<div class="abs" style="left:960px;top:190px;width:1.5px;height:770px;background:var(--line)"></div>
<div class="abs" style="left:100px;top:190px;width:780px">
  <div class="colhead">Without Code Mode</div>
  <div style="margin-top:50px">%s</div>
</div>
<div class="abs" style="left:1040px;top:190px;width:780px">
  <div class="colhead accent">With Code Mode</div>
  <div style="margin-top:50px">%s</div>
</div>
<div class="abs foot dim" style="left:100px;top:900px">3 tool calls &middot; Claude reads <b style="color:var(--text)">3 results</b></div>
<div class="abs foot dim" style="left:1040px;top:900px">3 tool calls &middot; Claude reads <b class="accent">1 result</b></div>
""" % (left, right)
page("mg1_compare", body, css)

# ---------------------------------------------------------------- MG2
css = """
.code{position:absolute;left:100px;top:300px;width:1720px;padding:40px 0;border:1.5px solid var(--line);border-radius:22px;background:var(--panel)}
.cl{display:flex;align-items:center;height:66px;font:400 36px/1 "JBM";white-space:pre}
.cl .gut{flex:none;width:120px;display:flex;align-items:center;justify-content:center;position:relative;height:66px}
.cl .rail{position:absolute;left:0;top:0;bottom:0;width:8px}
.leg{position:absolute;top:690px;width:520px}
.leg h3{margin:0;display:flex;align-items:center;gap:20px;font:600 42px/1 "Inter Display","Inter";letter-spacing:-.01em}
.leg p{margin:22px 0 0;font:400 33px/1.36 "Inter";color:var(--dim)}
"""
rails = ["var(--accent)", "var(--accent)", "var(--violet)", "var(--green)"]
badges = {0: ("1", "var(--accent)"), 2: ("2", "var(--violet)"), 3: ("3", "var(--green)")}
lines = ""
for i, c in enumerate(CODE):
    b = badges.get(i)
    bh = '<span class="badge" style="background:%s">%s</span>' % (b[1], b[0]) if b else ""
    lines += '<div class="cl"><div class="gut"><span class="rail" style="background:%s"></span>%s</div><div>%s</div></div>' % (rails[i], bh, c)
body = """
<div class="abs eyebrow" style="left:100px;top:116px">What Claude writes</div>
<div class="abs title" style="left:100px;top:160px">One piece of code, three tool calls</div>
<div class="code">%s</div>
<div class="leg" style="left:100px"><h3><span class="badge" style="background:var(--accent)">1</span>Find the file</h3>
  <p>Search with rg, then take the first match.</p></div>
<div class="leg" style="left:700px"><h3><span class="badge" style="background:var(--violet)">2</span>Edit it</h3>
  <p>The search result goes straight into the edit.</p></div>
<div class="leg" style="left:1300px"><h3><span class="badge" style="background:var(--green)">3</span>Test and return</h3>
  <p>The last line returns the file's path and the test output to Claude.</p></div>
""" % lines
page("mg2_code", body, css)

# ---------------------------------------------------------------- MG3a conversation
rows = """
<div class="ln"><span class="faint">&gt; </span>Raise the retry limit to 5</div>
<div class="gap"></div>
<div class="ln">%srg -l "function retryPolicy" src</div>
<div class="ln out dim">src/retryPolicy.ts</div>
<div class="gap"></div>
<div class="ln">%ssrc/retryPolicy.ts</div>
<div class="ln out dim">12      return {</div>
<div class="ln out del">13 -      maxAttempts: 3,</div>
<div class="ln out add">13 +      maxAttempts: 5,</div>
<div class="ln out dim">14        backoffMs: 250,</div>
<div class="gap"></div>
<div class="ln">%snpm test -- retryPolicy</div>
<div class="ln out green">tests passed</div>
""" % (tag("Bash"), tag("Edit"), tag("Bash"))
css = ".out.add,.out.del{margin-left:140px;padding-left:0;width:1000px}"
body = term(100, 84, 1720, 740, "retry-service", rows) + """
<div class="abs" style="left:100px;top:880px;font:600 52px/1.15 'Inter Display','Inter';letter-spacing:-.015em">
In the conversation you see the tool calls, <span class="accent">not the code</span>.</div>
"""
page("mg3a_conversation", body, css)

# ---------------------------------------------------------------- MG3b transcript viewer
css = """
.cblock{margin:8px 0 20px 140px;padding:18px 30px;border:1.5px solid rgba(242,184,75,.55);border-radius:14px;background:rgba(242,184,75,.06);
  font:400 29px/50px "JBM";white-space:pre;width:1400px}
.key{font-family:"Inter";font-weight:600}
"""
rows = """
<div class="ln">%s<span class="amber">%s</span></div>
<div class="cblock">%s</div>
<div class="ln">%srg -l "function retryPolicy" src</div>
<div class="ln">%ssrc/retryPolicy.ts</div>
<div class="ln">%snpm test -- retryPolicy</div>
<div class="gap"></div>
<div class="ln">%s<span class="amber" style="margin-right:20px;display:flex">%s</span><span class="sk" style="width:360px"></span></div>
""" % (tag("Code"), CARET_D, "\n".join(CODE), tag("Bash"), tag("Edit"), tag("Bash"), tag("Code"), CARET_R)
body = """
<div class="abs" style="left:100px;top:52px;display:flex;align-items:center;gap:18px">
  <span class="key">Ctrl</span><span class="dim" style="font:500 36px 'Inter'">+</span><span class="key">O</span>
  <span style="font:600 46px/1 'Inter Display','Inter';letter-spacing:-.015em;margin-left:24px">opens the transcript viewer</span>
</div>
""" + term(100, 168, 1720, 690, "retry-service &middot; transcript", rows) + """
<div class="abs" style="left:100px;top:892px;width:1720px;font:400 38px/1.35 'Inter';color:var(--dim)">
Each piece of code is a collapsed <span class="amber" style="font-weight:600">Code</span> row. Expand one to read the JavaScript.</div>
<div class="abs faint" style="left:100px;top:962px;font:400 28px/1.3 'Inter'">Grey bar: the row's expand hint. The docs don't give its wording.</div>
"""
page("mg3b_transcript", body, css)

# ---------------------------------------------------------------- MG4 stepper + frames
STEP_CSS = """
.steps{position:absolute;left:100px;top:104px;width:1720px;display:flex;gap:20px}
.st{flex:1;display:flex;align-items:center;gap:16px;white-space:nowrap;font:500 28px/1 "Inter";color:var(--faint);padding-bottom:22px;border-bottom:4px solid var(--line)}
.st .n{flex:none;width:46px;height:46px;border-radius:50%;border:2px solid currentColor;display:flex;align-items:center;justify-content:center;font:700 24px/1 "Inter"}
.st.done{color:var(--dim);border-color:#465063}
.st.on{color:var(--text);border-color:var(--accent)}
.st.on .n{background:var(--accent);border-color:var(--accent);color:var(--bg)}
.note{position:absolute;left:100px;width:1720px;font:400 38px/1.35 "Inter";color:var(--dim)}
.note b{color:var(--text);font-weight:600}
.t44 .body{font-size:44px;line-height:74px;padding-top:46px}
.t44 .ln{height:74px}
.pill{display:inline-block;margin-left:34px;padding:9px 22px;border-radius:999px;border:1.5px solid var(--accent);color:var(--accent);font:500 28px/1 "Inter"}
"""
NAMES = ["Check your version", "Launch with Code Mode", "Confirm", "Give it a task"]


def steps(active):
    out = '<div class="steps">'
    for i, n in enumerate(NAMES):
        cls = "on" if i in active else ("done" if i < min(active) else "")
        out += '<div class="st %s"><span class="n">%d</span>%s</div>' % (cls, i + 1, n)
    return out + "</div>"


rows = """
<div class="ln"><span class="faint">$ </span>claude --version</div>
<div class="ln dim">2.1.323 (Claude Code)<span class="pill">needs v2.1.323 or later</span></div>
<div class="gap"></div>
<div class="ln"><span class="faint">$ </span><span class="accent">CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1</span> claude<span class="cur"></span></div>
"""
body = steps([0, 1]) + term(100, 226, 1720, 470, "zsh", rows).replace('class="term"', 'class="term t44"') + """
<div class="note" style="top:760px">Set the variable in your <b>shell</b> to try Code Mode.<br>
Put it in your <b>user settings</b> to turn it on for every new session.</div>
"""
page("mg4a_shell", body, STEP_CSS)

css = STEP_CSS + """
.dlg{margin:6px auto 0;width:1180px;border:1.5px solid #465063;border-radius:16px;padding:44px 50px;background:var(--panel2)}
.opt{display:flex;align-items:center;gap:22px;height:84px;padding:0 26px;border-radius:12px;font:500 40px/1 "JBM";margin-top:14px}
.opt.sel{background:rgba(108,182,255,.14);color:var(--accent);border:1.5px solid rgba(108,182,255,.6)}
"""
rows = """
<div class="dlg">
  <div><span class="sk" style="width:620px"></span></div>
  <div style="margin-top:20px"><span class="sk" style="width:440px"></span></div>
  <div class="opt sel" style="margin-top:44px">%s Yes, turn on Code Mode</div>
  <div class="opt"><span style="width:26px"></span><span class="sk" style="width:330px;height:26px"></span></div>
</div>
""" % CARET_R
body = steps([2]) + term(100, 226, 1720, 560, "claude", rows) + """
<div class="note" style="top:836px">Claude Code asks <b>before your first Code Mode session</b>, then restarts.</div>
<div class="note" style="top:916px;font-size:28px;color:var(--faint)">Grey bars: wording the docs don't show. To be matched to a real session.</div>
"""
page("mg4b_confirm", body, css)

css = STEP_CSS + """
.status{display:inline-block;padding:10px 20px;border-radius:10px;background:rgba(108,182,255,.13);border:1.5px solid rgba(108,182,255,.55);
  font:400 31px/1.3 "JBM";white-space:nowrap}
.prompt{margin-top:60px;border:1.5px solid #465063;border-radius:16px;padding:34px 40px;font:400 40px/1.5 "JBM";white-space:normal;display:flex;gap:22px}
"""
rows = """
<div class="status"><span class="accent">Code Mode (experimental) is on</span> &middot; this session can be resumed only with Code Mode on</div>
<div class="prompt"><span class="faint">&gt;</span><span>Read every Markdown file in this project and list the links that point to local files that don't exist.<span class="cur"></span></span></div>
"""
body = steps([3]) + term(100, 226, 1720, 540, "claude", rows) + """
<div class="note" style="top:820px">That line near the top of the session means <b>Code Mode is running</b>.<br>
Then give Claude a task that takes many tool calls.</div>
"""
page("mg4c_session", body, css)

# ---------------------------------------------------------------- MG5 permissions
css = """
.box{position:absolute;border:1.5px solid var(--line);border-radius:18px;background:var(--panel);padding:28px 32px}
.box .h{font:600 25px/1 "Inter";letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}
.box .b{font:500 38px/1.22 "Inter";margin-top:16px}
.lane{position:absolute;font:600 40px/1 "Inter Display","Inter";letter-spacing:-.01em}
.strong{border:2px solid var(--accent);background:rgba(108,182,255,.1)}
.band{position:absolute;left:100px;width:1720px;border-radius:18px;padding:26px 36px;font:500 36px/1.3 "Inter"}
"""
arrow = ('<svg class="abs" style="left:0;top:0" width="1920" height="1080" fill="none" stroke="#6B7586" stroke-width="2.5" '
         'stroke-linecap="round" stroke-linejoin="round">'
         '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 0L10 5L0 10z" fill="#6B7586" stroke="none"/></marker></defs>'
         '<path d="M440 519H510V377H574" marker-end="url(#a)"/>'
         '<path d="M440 519H510V661H574" marker-end="url(#a)"/>'
         '<path d="M1120 377H1194" marker-end="url(#a)"/>'
         '<path d="M1120 661H1194" marker-end="url(#a)"/></svg>')
body = """
<div class="abs eyebrow" style="left:100px;top:70px">Permissions</div>
<div class="abs title" style="left:100px;top:110px">What gets checked, and when</div>
%s
<div class="box" style="left:100px;top:394px;width:340px;height:250px;border-color:rgba(242,184,75,.7);background:rgba(242,184,75,.06)">
  <div class="mono amber" style="font:700 52px/1 'JBM'">{ }</div>
  <div class="b" style="margin-top:20px">A piece of code Claude writes</div></div>

<div class="lane accent" style="left:580px;top:232px">Auto mode</div>
<div class="box strong" style="left:580px;top:286px;width:540px;height:182px"><div class="h">Before it runs</div>
  <div class="b">The classifier reviews the code, once</div></div>
<div class="box" style="left:1200px;top:286px;width:620px;height:182px"><div class="h">Each tool call</div>
  <div class="b dim">No classifier review<br>per call</div></div>

<div class="lane" style="left:580px;top:516px">Other permission modes</div>
<div class="box" style="left:580px;top:570px;width:540px;height:182px"><div class="h">Before it runs</div>
  <div class="b dim">The code starts<br>without a review</div></div>
<div class="box" style="left:1200px;top:570px;width:620px;height:182px"><div class="h">Each tool call</div>
  <div class="b">You're prompted, as usual<br>for that mode</div></div>

<div class="band" style="top:800px;border:1.5px solid rgba(86,200,145,.6);background:rgba(86,200,145,.08)">
  <span class="green" style="font-weight:700">In every mode:</span> each tool call still goes through your deny and ask rules
  and your PreToolUse hooks, under its usual name, such as <span class="mono" style="font-size:33px">Bash</span>.</div>
<div class="abs amber" style="left:100px;top:976px;width:1720px;font:500 32px/1.3 'Inter'">
  Auto mode's classifier can't see values computed at run time, such as a path taken from search output.</div>
""" % arrow
page("mg5_permissions", body, css)

# ---------------------------------------------------------------- MG6 long-running
X0, X1 = 400, 1820
W = X1 - X0
ten = round(W * 10 / 120)
ticks = ""
for m, lab in [(0, "0"), (30, "30 min"), (60, "1 h"), (90, "1 h 30"), (120, "2 h")]:
    x = X0 + W * m / 120
    ticks += '<div class="abs" style="left:%dpx;top:300px;width:1.5px;height:560px;background:var(--line)"></div>' % x
    ticks += '<div class="abs dim" style="left:%dpx;top:880px;width:200px;margin-left:-100px;text-align:center;font:500 30px/1 Inter">%s</div>' % (x, lab)
body = """
<div class="abs eyebrow" style="left:100px;top:84px">Long-running code</div>
<div class="abs title" style="left:100px;top:128px">Wait for it, or let it run in the background</div>
%s
<div class="abs" style="left:100px;top:352px;font:600 46px/1 'Inter Display','Inter'">Waiting</div>
<div class="abs" style="left:%dpx;top:336px;width:%dpx;height:80px;border-radius:12px;background:#D9DDE4"></div>
<div class="abs" style="left:%dpx;top:326px;width:5px;height:100px;border-radius:3px;background:var(--red)"></div>
<div class="abs" style="left:%dpx;top:352px;font:600 44px/1 'Inter';background:var(--bg);padding:0 18px"><span class="red">Stops after 10 minutes</span></div>
<div class="abs dim" style="left:%dpx;top:452px;font:400 33px/1.35 'Inter';background:var(--bg);padding:6px 18px 6px 0">
  Claude answers when the code finishes.<br>The 10 minutes include time you spend at permission prompts.</div>

<div class="abs" style="left:100px;top:632px;font:600 46px/1 'Inter Display','Inter'">Background</div>
<div class="abs" style="left:%dpx;top:616px;width:%dpx;height:80px;border-radius:12px;background:var(--accent);display:flex;align-items:center;justify-content:flex-end;
  padding-right:30px;font:700 44px/1 'Inter';color:var(--bg)">Up to 2 hours</div>
<div class="abs dim" style="left:%dpx;top:732px;font:400 33px/1.35 'Inter';background:var(--bg);padding:6px 18px 6px 0">
  Keep talking to Claude while it runs.<br>Start the session in <span class="mono" style="color:var(--text);font-size:30px">auto</span> or
  <span class="mono" style="color:var(--text);font-size:30px">bypassPermissions</span> mode.</div>
""" % (ticks, X0, ten, X0 + ten + 6, X0 + ten + 30, X0, X0, W, X0)
page("mg6_long", body)

# ---------------------------------------------------------------- Beat 7 overlay card
css = """
body{background:repeating-linear-gradient(135deg,#12151B 0 30px,#161A21 30px 60px)}
.cam{position:absolute;left:0;top:0;width:1060px;height:1080px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:18px}
.card{position:absolute;left:1060px;top:110px;width:780px;height:860px;border-radius:26px;border:1.5px solid #3A414E;background:#0E1014;padding:52px 48px}
.it{display:flex;gap:24px;align-items:flex-start;margin-top:36px;font:500 35px/1.28 "Inter"}
.it svg{flex:none;margin-top:2px}
.it small{display:block;font:400 25px/1.32 "Inter";color:var(--dim);margin-top:6px}
"""
items = [
    (CHECK, "Interactive session in a terminal", "Not -p, Agent SDK, VS Code, Desktop, cloud"),
    (CHECK, "Claude Code v2.1.323 or later", "The native build"),
    (CHECK, "Subscription or Console account", "Not through a gateway or cloud provider"),
    (CHECK, "A supported model", "Opus 5.5, Sonnet 5.5, Haiku 5.5 or Fable 5.2"),
    (CROSS, "Not available while it's on", "Remote Control, Claude in Chrome, computer use"),
]
lst = ""
for ic, a_, b_ in items:
    lst += '<div class="it">%s<div>%s%s</div></div>' % (ic, a_, ("<small>%s</small>" % b_) if b_ else "")
body = """
<div class="cam"><div class="eyebrow" style="color:#8B93A1;font-size:30px">On camera</div>
  <div style="font:400 30px Inter;color:#6B7586">your footage fills the frame, the card slides in</div></div>
<div class="card"><div class="eyebrow amber">Experimental &middot; off by default</div>
  <div class="title" style="font-size:58px;margin-top:22px">Before you turn it on</div>%s</div>
""" % lst
page("b7_card", body, css)

print("built", sorted(os.listdir(OUT)))
