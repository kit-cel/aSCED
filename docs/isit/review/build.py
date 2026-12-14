import base64, sys, re
from html.parser import HTMLParser
D="/home/pj9034/aSCED/.claude/worktrees/beam_search/docs/isit/"
t=open("template.html").read()
t=t.replace("  --paper-edge: #cfd8d5;\n","  --paper-edge: #cfd8d5;\n  --paper-ink: #5b6763;\n",1)
t=t.replace("color: #5b6763; margin-top","color: var(--paper-ink); margin-top")
imgs={"PRUNING":"figures/preview/preview_pruning.png","5G":"figures/preview/preview_5g.png","CCSDS128":"figures/preview/preview_ccsds128.png","CCSDS256":"figures/preview/preview_ccsds256.png","RULES":"tables/preview/preview_rules.png","COMPLEXITY":"tables/preview/preview_complexity.png"}
for k,p in imgs.items():
    t=t.replace("{{IMG_%s}}"%k,"data:image/png;base64,"+base64.b64encode(open(D+p,"rb").read()).decode())
assert "{{" not in t
import os; os.makedirs(D+"review",exist_ok=True)
open(D+"review/isit_figures.html","w").write(t)
# validate
VOID={"meta","link","img","br","hr","input","source","wbr","col"}
class P(HTMLParser):
    def __init__(s): super().__init__(); s.st=[]; s.err=[]; s.ids=[]
    def handle_starttag(s,tag,a):
        d=dict(a)
        if "id" in d: s.ids.append(d["id"])
        if tag not in VOID: s.st.append((tag,s.getpos()))
    def handle_endtag(s,tag):
        if not s.st or s.st[-1][0]!=tag: s.err.append((tag,s.getpos(),s.st[-1] if s.st else None)); 
        else: s.st.pop()
p=P(); p.feed(t); p.close()
print("errors",p.err[:5],"unclosed",p.st)
print("ids",p.ids, "dup", len(p.ids)!=len(set(p.ids)))
hrefs=re.findall(r'href="#([^"]+)"',t); print("broken anchors",[h for h in hrefs if h not in p.ids])
css=t.split("<style>")[1].split("</style>")[0]
# literal colors outside token blocks
body_css=re.sub(r':root[^{]*\{[^}]*\}','',css)
body_css=re.sub(r'@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme="light"\]\) \{[^}]*\}\s*\}','',body_css)
print("literal colors in components:",re.findall(r'#[0-9a-fA-F]{3,6}\b',body_css))
print("size bytes",len(t.encode()))
