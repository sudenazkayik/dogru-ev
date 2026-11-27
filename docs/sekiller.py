"""Rapor şekilleri: 4 haftalık sprint Gantt şeması ve ilan kontrol ajanı akış şeması.

    python docs/sekiller.py ../Gorseller        (yalnızca matplotlib gerekir)

Sprint görevleri SPRINT listesinde; Sprint_Plani_ve_Is_Bolumu.docx ile aynı tutulmalı.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402

RENK = {"Zeynep": "#257de0", "Sude": "#f47230", "Ortak": "#00b894"}
METIN, IKINCIL, IZGARA = "#191919", "#666666", "#e5e5e5"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": METIN,
                     "figure.dpi": 150, "savefig.bbox": "tight"})

BASLANGIC = date(2026, 11, 30)  # Pazartesi
# (görev, sorumlu, başlangıç günü, süre gün) — gün 0 = 30 Kasım 2026
SPRINT = [
    ("S1 · LLM'i bağla (Ollama, araç çağırma)", "Zeynep", 0, 3),
    ("S1 · Altın kümeleri büyüt (60 sorgu, 50 senaryo)", "Zeynep", 2, 4),
    ("S1 · Gerçek cihazda AR derlemesi + uçtan uca ölçüm", "Sude", 0, 4),
    ("S1 · Saha protokolü, 10 konut randevusu", "Sude", 3, 3),
    ("S1 · Öneri raporu v3 teslimi", "Ortak", 4, 2),
    ("S2 · Hibrit RAG (BM25 + gömme, RRF)", "Zeynep", 7, 4),
    ("S2 · LLM sadakat + enjeksiyon testleri", "Zeynep", 10, 3),
    ("S2 · pgvector + Alembic göçü, gömme önbelleği", "Sude", 7, 3),
    ("S2 · Derlem: yönetmelik madde metinleri", "Sude", 9, 3),
    ("S2 · Doğrulama raporu ekranı (mobil)", "Sude", 11, 2),
    ("S3 · Saha ölçümü: 10 konut / 40 oda", "Ortak", 14, 4),
    ("S3 · Bland-Altman analizi, M2_TOLERANS", "Zeynep", 17, 3),
    ("S3 · Saha verisi girişi, hata kaynakları", "Sude", 17, 3),
    ("S4 · Belge okuma aracı (tapu brüt alan)", "Zeynep", 21, 3),
    ("S4 · Sürüm 1 APK, demo verisi, kurulum", "Sude", 21, 3),
    ("S4 · Final rapor, sunum, demo videosu", "Ortak", 24, 3),
]


def gantt(klasor: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 5.6))
    for i, (ad, kim, bas, sure) in enumerate(SPRINT):
        ax.barh(i, sure, left=bas, height=0.62, color=RENK[kim], edgecolor="white", linewidth=2)
    ax.set_yticks(range(len(SPRINT)), [s[0] for s in SPRINT], fontsize=8)
    ax.invert_yaxis()
    gunler = range(0, 28, 7)
    ax.set_xticks([g + 3.5 for g in gunler],
                  [f"Hafta {g // 7 + 1}\n{(BASLANGIC + timedelta(g)):%d.%m} – "
                   f"{(BASLANGIC + timedelta(g + 6)):%d.%m}" for g in gunler], fontsize=8)
    for g in gunler:
        ax.axvline(g, color=IZGARA, linewidth=1, zorder=0)
    ax.set_xlim(0, 28)
    for k in ("top", "right", "left"):
        ax.spines[k].set_visible(False)
    ax.spines["bottom"].set_color(IZGARA)
    ax.tick_params(length=0, colors=IKINCIL)
    ax.legend(handles=[Patch(color=r, label=k) for k, r in RENK.items()], loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False)
    ax.set_title("DoğruEv Sürüm 1 · 4 haftalık sprint planı (30 Kasım – 27 Aralık 2026)",
                 loc="left", fontweight="bold", fontsize=11)
    fig.savefig(klasor / "08_sprint_gantt.png")
    plt.close(fig)


def _kutu(ax, x, y, w, h, metin, renk="#ffffff", kenar="#9a9a9a", kalin=False, kesikli=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", facecolor=renk,
                                edgecolor=kenar, linewidth=1.6 if kalin else 1.1, linestyle="--" if kesikli else "-"))
    ax.text(x + w / 2, y + h / 2, metin, ha="center", va="center", fontsize=8,
            fontweight="bold" if kalin else "normal", color=METIN)


def _ok(ax, a, b, metin=None, kesikli=False):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, color="#555555", linewidth=1.1,
                                 linestyle="--" if kesikli else "-"))
    if metin:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.12, metin, ha="center", fontsize=7, color=IKINCIL)


def ajan_akisi(klasor: Path) -> None:
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 6.3)
    ax.axis("off")
    kod, llm, rag = "#e8f1fc", "#fdf0e8", "#e5f7f2"
    _kutu(ax, 0.2, 4.6, 2.0, 1.0, "Mobil: \"İlanımı\nkontrol et\"\nPOST /listings/{id}/check")
    _kutu(ax, 2.8, 4.6, 2.4, 1.0, "gozlemler()\nölçüm · belge · kat · oda\n(PostgreSQL)", kod)
    _kutu(ax, 5.8, 4.6, 2.4, 1.0, "metin_iddialari()\nilan metninden m², oda,\n'ters dubleks' çıkarımı", kod)
    _kutu(ax, 8.6, 4.6, 2.2, 1.0, "kural_bulgulari()\nbulgu + ciddiyet\nKOD belirler", kod, kalin=True)
    _ok(ax, (2.2, 5.1), (2.8, 5.1))
    _ok(ax, (5.2, 5.1), (5.8, 5.1))
    _ok(ax, (8.2, 5.1), (8.6, 5.1))

    _kutu(ax, 8.6, 2.9, 2.2, 1.1, "madde(dayanak)\nher bulguya\nmevzuat maddesi", rag)
    _ok(ax, (9.7, 4.6), (9.7, 4.0))
    _kutu(ax, 4.3, 2.6, 3.4, 1.6, "LLM ajanı (ReAct, en çok 4 adım)\n\n1 düşün → mevzuat_ara(sorgu)\n"
                                 "2 madde metnini oku\n3 JSON: açıklama + ek_bulgular", llm, kalin=True)
    _ok(ax, (8.6, 3.45), (7.7, 3.45), "bulgular")
    _kutu(ax, 0.2, 2.6, 3.4, 1.6, "Mevzuat RAG (rag.py)\nBM25, madde düzeyinde parça\n"
                                 "İmar Yön. md.4 · KMK md.2 ·\nEİDS ilan kuralları", rag, kalin=True)
    _ok(ax, (4.3, 3.7), (3.6, 3.7), "sorgu")
    _ok(ax, (3.6, 3.1), (4.3, 3.1), "madde metni")

    _kutu(ax, 4.3, 0.5, 3.4, 1.2, "Yanıt: yöntem (llm | kural), bulgular +\nkaynak maddeler, açıklama", "#ffffff", kalin=True)
    _ok(ax, (6.0, 2.6), (6.0, 1.7))
    _kutu(ax, 8.4, 0.5, 2.4, 1.2, "LLM yok / hata / zaman aşımı:\nkural açıklaması döner\n(LLM_SAGLAYICI=kural)",
          "#f4f4f4", kesikli=True)
    _ok(ax, (8.4, 1.1), (7.7, 1.1), kesikli=True)
    _kutu(ax, 0.2, 0.5, 3.4, 1.2, "Planlanan (Sprint 2–4): hibrit getirme\n(BM25 + gömme, pgvector), "
                                 "belge_oku\naracı (tapu brüt alanı), sadakat denetimi", "#f4f4f4", kesikli=True)
    ax.text(0.2, 6.05, "İlan kontrol ajanı: kod ölçer ve karar verir, dil modeli mevzuata dayanarak açıklar",
            fontsize=11, fontweight="bold")
    ax.text(0.2, 0.15, "Mavi: deterministik kod · Turuncu: dil modeli · Yeşil: RAG · Kesikli: yedek yol / planlanan",
            fontsize=7.5, color=IKINCIL)
    fig.savefig(klasor / "09_ajan_rag_akisi.png")
    plt.close(fig)


def rapor_karti(klasor: Path) -> None:
    """eval/demo_kontrol.py çıktısını (ornek_dogrulama_raporu.json) rapora konacak görsele çevirir."""
    import json
    import textwrap

    yol = klasor / "ornek_dogrulama_raporu.json"
    if not yol.exists():
        return
    d = json.loads(yol.read_text(encoding="utf-8"))
    renk = {"yuksek": "#d03b3b", "orta": "#c77700", "bilgi": "#666666"}
    satirlar = [("Beyan 70 m² → 422", d["beyan_70_m2_reddi"]["yanit"]["detail"], "#d03b3b", "")]
    satirlar.append(("İlan açıldı", f"Beyan {d['ilan']['beyan_net_m2']:g} m², ölçülen net {d['ilan']['olculen_net_m2']:g} m²,"
                     f" Onaylı m² rozeti: {'evet' if d['ilan']['m2_onayli'] else 'hayır'}", "#1f7a3a", ""))
    for b in d["kontrol"]["bulgular"]:
        satirlar.append((f"{b['ciddiyet'].upper()} · {b['kod']}", b["mesaj"], renk[b["ciddiyet"]],
                         "; ".join(k["baslik"] for k in b["kaynaklar"])))
    fig, ax = plt.subplots(figsize=(10, 0.95 * len(satirlar) + 0.9))
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(satirlar) + 0.8)
    ax.text(0, len(satirlar) + 0.45, "Örnek doğrulama raporu · POST /listings/{id}/check (gerçek API çıktısı)",
            fontsize=11, fontweight="bold")
    for i, (etiket, mesaj, r, kaynak) in enumerate(satirlar):
        y = len(satirlar) - i - 0.5
        ax.text(0, y + 0.12, etiket, fontsize=8.5, fontweight="bold", color=r)
        ax.text(0, y - 0.12, textwrap.fill(mesaj, 120), fontsize=8, va="top", color=METIN)
        if kaynak:
            ax.text(10, y + 0.12, f"Dayanak: {kaynak}", fontsize=7.5, ha="right", color=IKINCIL)
        ax.axhline(y - 0.45, color=IZGARA, linewidth=0.8)
    fig.savefig(klasor / "11_ornek_dogrulama_raporu.png")
    plt.close(fig)


if __name__ == "__main__":
    klasor = Path(sys.argv[1] if len(sys.argv) > 1 else "../Gorseller")
    klasor.mkdir(parents=True, exist_ok=True)
    gantt(klasor)
    ajan_akisi(klasor)
    rapor_karti(klasor)
    print("yazıldı:", klasor / "08_sprint_gantt.png", klasor / "09_ajan_rag_akisi.png")
