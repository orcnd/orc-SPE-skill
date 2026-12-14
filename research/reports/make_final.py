"""Final report: all loops in one page. Usage: python reports/make_final.py BEST_TAG"""
import html
import json
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
best_tag = sys.argv[1]
E = html.escape


def res(tag):
    return json.load(open(R / f"tests/bench/results/{tag}.json"))


loops = [json.load(open(R / f"loops/loop{n}.json")) for n in range(1, 6)]
pts = []
for L in loops:
    for it in L["iterations"]:
        d = res(it["tag"])
        a = d["aggregate"]["all"]
        pts.append({"loop": L["loop"], **it, "master": d["master"], "saving": a["token_saving"], "tv": d.get("test_version", 1 if L["loop"] == 1 else 2),
                    "skill_tokens": d["skill_tokens"], "fid": a["fidelity"], "beh": a.get("behavior")})

first, best = res("loop1-it0"), res(best_tag)
fa, ba = first["aggregate"]["all"], best["aggregate"]["all"]

# chart
W, H, P = 960, 300, 44
lo, hi = 60, 95
n = len(pts)
X = lambda i: P + i * (W - 2 * P) / (n - 1)
Y = lambda v: H - P - (v - lo) * (H - 2 * P) / (hi - lo)
grid = "".join(f'<line x1="{P}" x2="{W-P}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="var(--grid)"/><text x="{P-8}" y="{Y(v)+4:.0f}" text-anchor="end" class="ax">{v}</text>' for v in range(lo, hi + 1, 5))
bands, segs = "", ""
for L in loops:
    idx = [i for i, p in enumerate(pts) if p["loop"] == L["loop"]]
    x0, x1 = X(idx[0]) - 10, X(idx[-1]) + 10
    shade = "var(--band)" if L["loop"] % 2 else "transparent"
    bands += f'<rect x="{x0:.0f}" y="{P-20}" width="{x1-x0:.0f}" height="{H-2*P+20}" fill="{shade}"/><text x="{(x0+x1)/2:.0f}" y="{P-6}" text-anchor="middle" class="ax">Loop {L["loop"]}</text>'
    segs += '<polyline fill="none" stroke="var(--line)" stroke-width="2" points="' + " ".join(f'{X(i):.0f},{Y(pts[i]["master"]):.0f}' for i in idx) + '"/>'
dots = "".join(
    f'<circle cx="{X(i):.0f}" cy="{Y(p["master"]):.0f}" r="6" fill="{"var(--keep)" if p["decision"].startswith(("keep","baseline")) else "var(--rev)"}" stroke="var(--bg)" stroke-width="2"><title>{p["tag"]} · {p["master"]} · test v{p["tv"]} · {E(p["decision"])}\n{E(p["change"])}</title></circle>'
    for i, p in enumerate(pts))

cards = ""
for L in loops:
    its = [p for p in pts if p["loop"] == L["loop"]]
    b = max(its, key=lambda p: p["master"])
    cards += f'''<a class="card" href="loop{L["loop"]}.html"><div class="ln">Loop {L["loop"]}</div><h3>{E(L["title"].split("—",1)[-1].strip())}</h3>
<div class="big">{its[0]["master"]} → {b["master"]}</div><div class="mut">{len(its)} iterasyon · {L["window"]}</div><p>{E(L["findings"][0])}</p></a>'''

rows = "".join(f'<tr><td>L{p["loop"]}</td><td>{p["tag"].split("-")[1]}</td><td>v{p["tv"]}</td><td>{E(p["change"])}</td><td><b>{p["master"]}</b></td><td>{p["saving"]*100:.0f}%</td><td>{p["skill_tokens"]}</td><td class="{"k" if p["decision"].startswith(("keep","baseline")) else "r"}">{E(p["decision"])}</td></tr>' for p in pts)

src = {json.loads(l)["id"]: json.loads(l)["prompt"] for l in open(R / "tests/bench/cases.jsonl")}
exs = ""
for cid in ("c08", "h01", "c01"):
    c = [x for x in best["cases"] if x["id"] == cid][0]
    exs += f'<h3>{cid} · {c["cat"]} · {c["tokens_src"]} → {round(c["tokens_rw"])} token · fidelity {c["fidelity"]:.2f}</h3><div class="two"><pre>{E(src[cid])}</pre><pre>{E(c["rewrite"])}</pre></div>'

d = json.load(open(R / "skill/ste-prompt/dictionary.json"))
dstats = f'{len(d["approved"])} onaylı kelime · {len(d["rejected"])} yasaklı→onaylı eşleme · {len(d["phrases"])} kalıp ifade · {len(d["vague"])} belirsiz · {len(d["hedges"])} hedge · {len(d["fillers"])} dolgu · {len(d["labels"])} etiket'
skill = E((R / "skill/ste-prompt/SKILL.md").read_text())
li = lambda L: "".join(f"<li>{x}</li>" for x in L)

FINDINGS = [
    "<b>Etiketli STE yapısı kısa promptta pahalı.</b> v0.1 rewrite'ları kaynaktan 2.4x uzundu. Kazancı 'compact register' getirdi: satır başına tek etiket, artikel ve nokta yok, adımlar zincir halinde.",
    "<b>Skill = kurallar + araç döngüsü.</b> Model 'tekrar etme' gibi soyut kurallara zayıf uyuyor. Linter'ın somut geri bildirimi ve 2 fix pass en büyük tek kazancı verdi.",
    "<b>Prompt'lar için STE'ye PREFER modalı gerekiyor.</b> Hedge'leri silmek (klasik STE kuralı) 'try to keep under 200' gibi yumuşak bir isteği sert sınıra çeviriyor.",
    "<b>Kaynak = veri.</b> Prompt hakkında prompt (optimizer) yeniden yazılırken model kaynağı talimat sanıp STE-P kurallarını çıktıya kopyaladı (fidelity 0.125).",
    "<b>Operatörler de tek anlamlı olmalı.</b> '>' shell redirect ya da öncelik olarak okunuyordu; '→' clarity'yi 8 puan artırdı.",
    "<b>Model bağımlılığı büyük.</b> Aynı skill Haiku'da %19, Sonnet'te %32 tasarruf sağlıyor. Sonnet'te sorun tersine dönüyor: aşırı sıkıştırma ('STATE minus METRIC') → 'her madde fiil + nesne' kuralı.",
    "<b>Sahiplik etiketleri işe yaramadı.</b> STATE (you write/given), STOP (harness) iki modelle iki kez denendi, kazanç sağlamadı.",
    "<b>Replacement tablosu gereksiz.</b> Çıkarıldı, kelime denetimini linter yapıyor. Skill maliyeti -%44, skor ölçüm hassasiyeti içinde.",
    "<b>Davranış korunuyor.</b> 17 probla STE-P rewrite'lar orijinal promptlarla aynı oranda geçiyor (0.94 / 0.94).",
]
TESTS = [
    "<b>v1</b>: 150+ statik test (sözlük kendi kurallarıyla çelişiyor mu, token ekonomisi, SKILL.md kendi kurallarına uyuyor mu) + linter unit testleri + 20 vakalık LLM benchmark (14 train / 6 holdout).",
    "<b>v2</b>: Judge yalnızca rewrite'ın yeni eklediği belirsizliği cezalandırıyor, miras kalanı ayrı sayıyor; [?x] boşluk işaretleri uydurma kısıt sayılmıyor.",
    "<b>v3</b>: Her vaka 2 tekrarla ortalanıyor (gürültü ±2 → ±0.1); 12 davranış probu; BUDGET'ın lint skorunda çift sayılması hatası düzeltildi.",
    "<b>v4</b>: 17 prob; not_regex kontrolü; her prob önce orijinal promptla doğrulanıyor (h02 probu yanlış şeyi ölçüyordu).",
]
PROCESS = [
    "Loop 1 it9: 5 değişiklik tek iterasyonda denendi; hangisinin zarar verdiği ayrılamadı, geri alındı. Sonrasında her iterasyon tek değişiklik + snapshot.",
    "Loop 2 it1: cp hatası && zincirini kırdı, değişiklik uygulanmadan koşuldu; kazara iyi bir gürültü sondası oldu.",
    "Loop 1 boyunca toplam skor yanlış lint alanını kullanıyordu (Loop 2'de bulundu). Kararlar göreli olduğu için geçerli, ama test sürümleri arasında mutlak skorlar kıyaslanamaz.",
    "Loop 4, 5 saatlik kota yüzünden ikiye bölündü.",
]

out = f'''<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>STE-P · 5 loop özeti</title>
<style>
:root{{--bg:#fbfaf7;--fg:#1c1b19;--mut:#6b6860;--grid:#e8e5de;--band:#f1eee7;--line:#2d5bd0;--keep:#1f8a55;--rev:#c2412d;--card:#fff;--bd:#e4e0d6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--fg:#ecebe6;--mut:#9b988f;--grid:#2b2a27;--band:#1d1d1b;--line:#7ea2ff;--keep:#4cc38a;--rev:#ff7a63;--card:#1c1c1a;--bd:#2f2e2a}}}}
body{{background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,system-ui,sans-serif;margin:0}}main{{max-width:1080px;margin:0 auto;padding:56px 28px}}
h1{{font-size:46px;line-height:1.05;margin:0 0 12px;letter-spacing:-.02em}}h2{{font-size:24px;margin:64px 0 16px}}.lead{{font-size:19px;color:var(--mut);max-width:760px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:36px 0}}.kpi{{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:18px}}.kpi b{{display:block;font-size:30px;letter-spacing:-.01em}}.kpi span{{color:var(--mut);font-size:13px}}
.ax{{font-size:11px;fill:var(--mut)}}.mut{{color:var(--mut);font-size:13px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}}.card{{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:16px;color:inherit;text-decoration:none;transition:border-color .15s}}.card:hover{{border-color:var(--line)}}.card h3{{font-size:15px;margin:4px 0 8px}}.card p{{font-size:13px;color:var(--mut)}}.ln{{font-size:12px;color:var(--line);font-weight:600}}.big{{font-size:22px;font-weight:600}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{border-bottom:1px solid var(--bd);padding:7px 6px;text-align:left;vertical-align:top}}.k{{color:var(--keep)}}.r{{color:var(--rev)}}
pre{{background:var(--card);border:1px solid var(--bd);padding:14px;border-radius:10px;white-space:pre-wrap;font-size:12.5px;margin:0}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}li{{margin:6px 0}}
details summary{{cursor:pointer;color:var(--line)}}@media(max-width:720px){{.kpis,.two{{grid-template-columns:1fr 1fr}}h1{{font-size:34px}}}}
</style><main>
<div class="mut">ai-smart-dict · 13 Aralık 2026 · 5 self-improving loop</div>
<h1>STE-P: havacılık İngilizcesinden prompt diline</h1>
<p class="lead">ASD-STE100'ün kuralları (tek kelime = tek anlam, tek cümle = tek talimat, onaylı sözlük) promptlar için yeniden tasarlandı, test edildi ve 5 döngüde kendi kendini iyileştirdi. Sonuç: bir skill, bir sözlük, bir linter ve sürekli büyüyen bir test suite'i.</p>
<div class="kpis">
<div class="kpi"><span>Token tasarrufu</span><b>{fa["token_saving"]*100:+.0f}% → {ba["token_saving"]*100:+.0f}%</b><span>v0.1 rewrite'lar 2.4x uzundu</span></div>
<div class="kpi"><span>Kısıt korunumu (fidelity)</span><b>{ba["fidelity"]:.2f}</b><span>Sonnet judge, 20 vaka × 2</span></div>
<div class="kpi"><span>Davranış eşdeğerliği</span><b>{(ba.get("behavior") or 0):.2f}</b><span>orijinal promptlar: 0.94 (17 prob)</span></div>
<div class="kpi"><span>Skill maliyeti</span><b>{first["skill_tokens"]} → {best["skill_tokens"]}</b><span>bağlama yüklenen token</span></div>
</div>
<h2>Skor yolculuğu</h2>
<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Master skor, iterasyon bazında">{bands}{grid}{segs}{dots}</svg>
<p class="mut">● yeşil: tutuldu / baseline · ● kırmızı: geri alındı ya da gürültü sondası. Noktanın üzerine gelince detay. Test sürümü her loop'ta güçlendi (v1→v4), bu yüzden loop'lar arası düşüşler skill'in değil testin zorlaşmasından kaynaklanıyor. Loop 3'te rewriter Haiku'dan Sonnet'e geçti.</p>
<h2>Loop'lar</h2><div class="cards">{cards}</div>
<h2>Ne öğrendik</h2><ol>{li(FINDINGS)}</ol>
<h2>Test suite nasıl büyüdü</h2><ul>{li(TESTS)}</ul>
<h2>Önce / sonra (en iyi koşu: {best_tag})</h2>{exs}
<h2>Tüm iterasyonlar</h2><table><tr><th>Loop</th><th>#</th><th>Test</th><th>Değişiklik</th><th>Master</th><th>Tasarruf</th><th>Skill tok.</th><th>Karar</th></tr>{rows}</table>
<h2>Süreç hataları (dürüst kayıt)</h2><ul>{li(PROCESS)}</ul>
<h2>Skill</h2><p class="mut">{dstats}</p>
<p>Kullanım: <code>skill/ste-prompt/</code> klasörünü <code>~/.claude/skills/</code> altına kopyala. Prompt yaz → <code>python ste_lint.py FILE --source ORIGINAL</code> → hataları düzelt (en fazla 2 tur). Self-improving loop'larda optimizer prompt'u da, ürettiği prompt'lar da bu linter'dan geçer.</p>
<details><summary>Güncel SKILL.md</summary><pre>{skill}</pre></details>
</main></html>'''
(R / "reports/final.html").write_text(out)
print(R / "reports/final.html")
