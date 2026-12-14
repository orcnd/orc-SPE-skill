import json,sys,html
from pathlib import Path
R=Path(__file__).resolve().parents[1]
n=sys.argv[1]; notes=json.load(open(R/f"loops/loop{n}.json"))
its=[]
for it in notes["iterations"]:
    d=json.load(open(R/f"tests/bench/results/{it['tag']}.json")); a=d["aggregate"]["all"]
    its.append({**it,"master":d.get("master"),"saving":a["token_saving"],"fid":a["fidelity"],"clar":a["clarity"],"ho":d["aggregate"].get("holdout",{}).get("score")})
best=max(its,key=lambda x:x["master"]); base=its[0]
W,H,P=760,260,40; lo,hi=60,90
X=lambda i:P+i*(W-2*P)/max(1,len(its)-1); Y=lambda v:H-P-(v-lo)*(H-2*P)/(hi-lo)
pts=" ".join(f"{X(i):.0f},{Y(x['master']):.0f}" for i,x in enumerate(its))
dots="".join(f'<circle cx="{X(i):.0f}" cy="{Y(x["master"]):.0f}" r="6" fill="{"#2a7" if x["decision"].startswith(("keep","baseline")) else "#c44"}" stroke="#fff" stroke-width="2"><title>{x["tag"]}: {x["master"]} — {html.escape(x["decision"])}</title></circle>' for i,x in enumerate(its))
grid="".join(f'<line x1="{P}" x2="{W-P}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="#e5e5e5"/><text x="{P-8}" y="{Y(v)+4:.0f}" text-anchor="end" font-size="11" fill="#777">{v}</text>' for v in range(lo,hi+1,10))
rows="".join(f'<tr><td>{x["tag"].split("-")[1]}</td><td>{html.escape(x["change"])}</td><td><b>{x["master"]}</b></td><td>{x["saving"]*100:.0f}%</td><td>{x["fid"]:.2f}</td><td>{x["ho"]:.3f}</td><td class="{"k" if x["decision"].startswith(("keep","baseline")) else "r"}">{html.escape(x["decision"])}</td><td>{html.escape(x["note"])}</td></tr>' for x in its)
li=lambda L:"".join(f"<li>{html.escape(s)}</li>" for s in L)
bd=json.load(open(R/f"tests/bench/results/{best['tag']}.json")); ex=[c for c in bd["cases"] if c["id"]==notes["example_case"]][0]
src=[json.loads(l) for l in open(R/"tests/bench/cases.jsonl") if json.loads(l)["id"]==ex["id"]][0]["prompt"]
skill=html.escape((R/"skill/ste-prompt/SKILL.md").read_text())
out=f"""<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><title>STE-P · Loop {n}</title>
<style>body{{font:15px/1.55 -apple-system,system-ui,sans-serif;max-width:1000px;margin:40px auto;padding:0 24px;color:#1b1b1b}}h1{{font-size:34px;margin:0}}.sub{{color:#666}}
.kpis{{display:flex;gap:16px;margin:28px 0}}.kpi{{flex:1;border:1px solid #e3e3e3;border-radius:10px;padding:16px}}.kpi b{{font-size:28px;display:block}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{border-bottom:1px solid #eee;padding:6px;text-align:left;vertical-align:top}}.k{{color:#1a7f4b}}.r{{color:#b33}}
pre{{background:#f6f6f4;padding:14px;border-radius:8px;white-space:pre-wrap;font-size:12.5px}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}h2{{margin-top:40px}}</style>
<h1>STE-P — Loop {n}</h1><div class="sub">{html.escape(notes['title'])} · {notes['window']} · ASD-STE100'den türetilmiş prompt dili</div>
<div class="kpis"><div class="kpi">Master skor<b>{base['master']} → {best['master']}</b>baseline → en iyi ({best['tag']})</div>
<div class="kpi">Token tasarrufu<b>{base['saving']*100:.0f}% → {best['saving']*100:.0f}%</b>tüm vakalar, o200k</div>
<div class="kpi">Fidelity<b>{best['fid']:.2f}</b>kaynak kısıtları korunuyor</div><div class="kpi">İterasyon<b>{len(its)}</b>{sum(1 for x in its if x['decision'].startswith('revert'))} geri alındı</div></div>
<h2>Master skor / iterasyon</h2><svg viewBox="0 0 {W} {H}" width="100%">{grid}<polyline points="{pts}" fill="none" stroke="#2c5fd6" stroke-width="2"/>{dots}</svg>
<div class="sub">● yeşil = tutuldu · ● kırmızı = geri alındı/sondaj. Üzerine gelince detay. Master = 100·(0.2·statik test + 0.8·benchmark). Gürültü ≈ ±2.</div>
<h2>İterasyonlar</h2><table><tr><th>#</th><th>Değişiklik</th><th>Master</th><th>Tasarruf</th><th>Fid.</th><th>Holdout</th><th>Karar</th><th>Not</th></tr>{rows}</table>
<h2>Bulgular</h2><ul>{li(notes['findings'])}</ul><h2>Test suite iyileştirmeleri</h2><ul>{li(notes['test_improvements'])}</ul>
<h2>Örnek: {ex['id']} ({ex['tokens_src']} → {ex['tokens_rw']} token)</h2><div class="two"><pre>{html.escape(src)}</pre><pre>{html.escape(ex['rewrite'])}</pre></div>
<h2>Sıradaki</h2><ul>{li(notes['next'])}</ul><h2>Güncel SKILL.md</h2><pre>{skill}</pre></html>"""
(R/f"reports/loop{n}.html").write_text(out); print(R/f"reports/loop{n}.html")
