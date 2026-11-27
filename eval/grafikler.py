"""Değerlendirme ve simülasyon grafikleri (rapor görselleri).

Docker içinde, testlerle birlikte (README "Değerlendirme" bölümü):
    python eval/grafikler.py <cikti_klasoru> [pytest_junit.xml]

Ölçüm grafikleri SİMÜLASYONDUR: köşe gürültüsü ve ölçek hatası varsayımla verilir, saha verisi değildir.
Saha testi bitince aynı Bland-Altman analizi gerçek CSV ile eval/olcum_analizi.py üzerinden yapılır.
"""

import csv
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from dogruev_ml.layout import OlcumHatasi, kose_olcumu, panorama_olcumu  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from olcum_analizi import ozet  # noqa: E402
from tests.degerlendirme import ajan_sonuclari, kod_metrikleri, rag_metrikleri, rag_sonuclari  # noqa: E402

RENK = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # kategorik sıra sabit
METIN, IKINCIL, IZGARA = "#191919", "#666666", "#e5e5e5"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": METIN, "axes.labelcolor": METIN,
    "axes.edgecolor": IZGARA, "xtick.color": IKINCIL, "ytick.color": IKINCIL, "axes.grid": True,
    "grid.color": IZGARA, "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlelocation": "left", "lines.linewidth": 2,
    "figure.dpi": 150, "savefig.bbox": "tight", "legend.frameon": False,
})
RNG = np.random.default_rng(42)


def _y(v: float) -> str:
    """Türkçe yüzde biçimi: -0.012 değil, −%0,01."""
    return ("−" if v < 0 else "") + f"%{abs(v):.2f}".replace(".", ",")


def _kaydet(fig, klasor: Path, ad: str, not_: str | None = None) -> None:
    if not_:
        fig.text(0.01, -0.07, not_, fontsize=8, color=IKINCIL, ha="left", va="top")
    fig.savefig(klasor / ad)
    plt.close(fig)
    print("yazıldı:", klasor / ad)


def _cubuk_etiket(ax, cubuklar, bicim="{:.2f}"):
    for c in cubuklar:
        ax.text(c.get_width() + 0.01, c.get_y() + c.get_height() / 2, bicim.format(c.get_width()),
                va="center", fontsize=8, color=METIN)


# ---------------------------------------------------------------- RAG ve ajan

def rag_grafigi(klasor: Path) -> None:
    s = rag_sonuclari()
    gruplar = [("Doğrudan sorgular", [r for r in s if not r["zor"]]), ("Eş anlamlı sorgular", [r for r in s if r["zor"]])]
    adlar = list(rag_metrikleri(s))
    y = np.arange(len(adlar))
    fig, ax = plt.subplots(figsize=(7, 3.4))
    for i, (ad, satirlar) in enumerate(gruplar):
        m = rag_metrikleri(satirlar)
        c = ax.barh(y + (0.2 - 0.4 * i), [m[a] for a in adlar], height=0.36, color=RENK[i],
                    label=f"{ad} (n={len(satirlar)})", edgecolor="white", linewidth=2)
        _cubuk_etiket(ax, c)
    ax.set_yticks(y, adlar)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.1)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.1), ncol=2, fontsize=8)
    m = rag_metrikleri(s)
    ax.set_title(f"Mevzuat RAG'ı (BM25): Recall@3 = {m['Recall@3']:.2f}, MRR = {m['MRR']:.2f}")
    _kaydet(fig, klasor, "01_rag_getirme_isabeti.png",
            f"{len(s)} altın sorgu, 14 madde bölümü. Kaynak: backend/tests/veri/rag_altin.json")


def ajan_grafigi(klasor: Path) -> None:
    s = ajan_sonuclari()
    m = kod_metrikleri(s)
    kodlar = list(m)
    y = np.arange(len(kodlar))
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for i, (anahtar, ad) in enumerate([("kesinlik", "Kesinlik (precision)"), ("duyarlilik", "Duyarlılık (recall)")]):
        c = ax.barh(y + (0.2 - 0.4 * i), [m[k][anahtar] for k in kodlar], height=0.36, color=RENK[i],
                    label=ad, edgecolor="white", linewidth=2)
        _cubuk_etiket(ax, c)
    ax.set_yticks(y, [f"{k} (n={m[k]['destek']})" for k in kodlar], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.15)
    ax.grid(axis="y", visible=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.08), ncol=2, fontsize=8)
    normal = [r for r in s if not r["bilinen_sinir"]]
    sinir = [r for r in s if r["bilinen_sinir"]]
    ax.set_title(f"İlan kontrol ajanı, kural katmanı: {sum(r['dogru'] for r in normal)}/{len(normal)} senaryo doğru")
    _kaydet(fig, klasor, "02_ajan_bulgu_kodlari.png",
            f"Tüm {len(s)} senaryo üzerinden; {len(sinir)} 'bilinen sınır' senaryosu (sayı yazıyla, arsa alanı, "
            "'balkon dahil') LLM katmanına bırakılır.\nKaynak: backend/tests/veri/ajan_senaryolari.json")


# ---------------------------------------------------------------- Ölçüm simülasyonu

def oda_uret() -> np.ndarray:
    w, d = RNG.uniform(2.2, 7.5), RNG.uniform(2.2, 6.0)
    if RNG.random() < 0.3:  # L biçimli oda
        cw, cd = RNG.uniform(0.25, 0.5) * w, RNG.uniform(0.25, 0.5) * d
        return np.array([[0, 0], [w, 0], [w, d - cd], [w - cw, d - cd], [w - cw, d], [0, d]])
    return np.array([[0, 0], [w, 0], [w, d], [0, d]])


def ar_olc(p: np.ndarray, kose_ss: float, olcek_ss: float) -> float | None:
    """AR köşe modu: her köşeye kose_ss (m) gürültü + oturum ölçek hatası (oran)."""
    gurultulu = p * (1 + RNG.normal(0, olcek_ss)) + RNG.normal(0, kose_ss, p.shape)
    try:
        return kose_olcumu(gurultulu.tolist())[0]
    except OlcumHatasi:
        return None


def _alan(p):
    x, y = p[:, 0], p[:, 1]
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def mape_grafigi(klasor: Path) -> None:
    sinirlar = np.array([4, 8, 12, 16, 20, 25, 30, 45])
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for i, ss in enumerate([0.01, 0.02, 0.03, 0.05]):
        gercek, hata = [], []
        for _ in range(4000):
            p = oda_uret()
            olc = ar_olc(p, ss, 0)
            if olc is not None:
                gercek.append(_alan(p))
                hata.append(abs(olc - gercek[-1]) / gercek[-1] * 100)
        gercek, hata = np.array(gercek), np.array(hata)
        idx = np.digitize(gercek, sinirlar)
        orta = [(sinirlar[j - 1] + sinirlar[j]) / 2 for j in range(1, len(sinirlar))]
        deger = [hata[idx == j].mean() for j in range(1, len(sinirlar))]
        ax.plot(orta, deger, marker="o", markersize=5, color=RENK[i], label=f"köşe hatası σ = {ss * 100:.0f} cm")
        ax.annotate(f"{ss * 100:.0f} cm", (orta[-1], deger[-1]), xytext=(6, 0), textcoords="offset points",
                    fontsize=8, color=METIN, va="center")
    ax.set_xlabel("Gerçek oda alanı (m²)")
    ax.set_ylabel("Ortalama mutlak yüzde hata (%)")
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=8)
    ax.set_title("AR köşe modu: küçük odalarda bağıl hata büyür")
    _kaydet(fig, klasor, "03_ar_hata_oda_boyutu.png",
            "SİMÜLASYON (saha verisi değil): 4.000 dikdörtgen/L oda × 4 gürültü düzeyi, ölçek hatası yok. "
            "Ölçüm: dogruev_ml.layout.kose_olcumu.")


def konut_hatalari(n: int = 5000, kose_ss: float = 0.03, olcek_ss: float = 0.01) -> np.ndarray:
    oranlar = []
    for _ in range(n):
        odalar = [oda_uret() for _ in range(RNG.integers(4, 8))]
        olcumler = [ar_olc(p, kose_ss, olcek_ss) for p in odalar]
        if None not in olcumler:
            oranlar.append(sum(olcumler) / sum(_alan(p) for p in odalar))
    return np.array(oranlar)  # ölçülen / gerçek


def tolerans_grafigi(klasor: Path) -> dict:
    oran = konut_hatalari()
    tol = np.linspace(0, 0.08, 81)
    seriler = [
        ("Dürüst ilan reddedilir", lambda t: np.mean(1.0 > oran * (1 + t))),
        ("%5 şişirilmiş ilan geçer", lambda t: np.mean(1.05 <= oran * (1 + t))),
        ("%10 şişirilmiş ilan geçer", lambda t: np.mean(1.10 <= oran * (1 + t))),
    ]
    fig, ax = plt.subplots(figsize=(7, 3.9))
    for i, (ad, f) in enumerate(seriler):
        deger = np.array([f(t) for t in tol]) * 100
        ax.plot(tol * 100, deger, color=RENK[i], label=ad)
    ax.axvline(3, color=IKINCIL, linewidth=1, linestyle="--")
    ax.text(3.1, 95, "şu anki M2_TOLERANS = %3", fontsize=8, color=IKINCIL)
    ax.set_xlabel("Tolerans (%)")
    ax.set_ylabel("Olasılık (%)")
    ax.set_xlim(0, 8)
    ax.set_ylim(-2, 102)
    ax.legend(fontsize=8, loc="center right")
    ax.set_title("'Ölçülenden büyük m² girilemez' kuralı: adillik ve caydırıcılık")
    hata = (oran - 1) * 100
    _kaydet(fig, klasor, "04_tolerans_adillik.png",
            f"SİMÜLASYON: {len(oran)} konut (4–7 oda), köşe σ = 3 cm, oda başına ölçek hatası σ = %1. "
            f"Konut toplam alan hatası: ort. {_y(hata.mean())}, %95 aralık {_y(np.percentile(hata, 2.5))} .. "
            f"{_y(np.percentile(hata, 97.5))}. %3 toleransta dürüst ilanın reddedilme olasılığı "
            f"{_y(np.mean(1.0 > oran * 1.03) * 100)}.")
    return {"t3_dürüst_red": float(np.mean(1.0 > oran * 1.03)), "t3_%10_gecer": float(np.mean(1.10 <= oran * 1.03)),
            "konut_mape": float(np.abs(hata).mean())}


def bland_altman_grafigi(klasor: Path) -> dict:
    yol = klasor / "sentetik_saha.csv"
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["konut_id", "oda_id", "olcen", "yontem", "lazer_m2", "olculen_m2"])
        for k in range(12):
            for o in range(RNG.integers(3, 6)):
                p = oda_uret()
                olc = ar_olc(p, 0.03, 0.01)
                if olc is not None:
                    w.writerow([f"K{k + 1}", o + 1, "A", "ar_kose", round(_alan(p) * (1 + RNG.normal(0, 0.004)), 2), olc])
    with open(yol, encoding="utf-8") as f:
        o = ozet(list(csv.DictReader(f)))
    ba = o["ba"]
    fig, ax = plt.subplots(figsize=(7, 3.9))
    ax.scatter(ba["ortalama"], ba["fark"], s=36, color=RENK[0], edgecolor="white", linewidth=1.5, zorder=3)
    for deger, ad in [(ba["yan"], "yan"), (ba["alt"], "−1,96 SS"), (ba["ust"], "+1,96 SS")]:
        ax.axhline(deger, color=IKINCIL, linewidth=1, linestyle="-" if ad == "yan" else "--")
        ax.text(ax.get_xlim()[1], deger, f" {ad}: {_y(deger)}", fontsize=8, color=METIN, va="center")
    ax.set_xlabel("İki ölçümün ortalaması (m²)")
    ax.set_ylabel("Fark: (AR − lazer) / lazer (%)")
    ax.set_title("Bland-Altman uyum analizi (saha testi biçimi)")
    _kaydet(fig, klasor, "05_bland_altman_sentetik.png",
            f"SENTETİK VERİ, {o['oda_sayisi']} oda / {o['konut_sayisi']} konut: analiz hattını göstermek içindir. "
            f"Oda MAPE {_y(o['oda_mape'])}, konut MAPE {_y(o['konut_mape'])}; konut düzeyi uyum sınırları "
            f"{_y(o['ba_konut']['alt'])} .. {_y(o['ba_konut']['ust'])}.\n"
            "Saha testinde aynı grafik: python eval/olcum_analizi.py saha.csv")
    return o


def panorama_grafigi(klasor: Path) -> None:
    """4×5 m oda, kamera 1,5 m'de; kamera yüksekliği yanlış girilirse alan hatası."""
    w, h = 1024, 1.5
    boylam = (np.arange(w) + 0.5) / w * 2 * np.pi - np.pi
    uzaklik = np.minimum(2.0 / np.maximum(np.abs(np.sin(boylam)), 1e-9), 2.5 / np.maximum(np.abs(np.cos(boylam)), 1e-9))
    enlem = np.arctan(h / uzaklik)
    gercek = panorama_olcumu(enlem, h)[0]
    sapma = np.linspace(-0.10, 0.10, 21)
    hata = [(panorama_olcumu(enlem, h + d)[0] / gercek - 1) * 100 for d in sapma]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(sapma * 100, hata, color=RENK[0], marker="o", markersize=4)
    ax.axhspan(-3, 3, color=IZGARA, alpha=0.6, linewidth=0)
    ax.text(-10, 3.6, "±%3 tolerans bandı", fontsize=8, color=IKINCIL)
    ax.set_xlabel("Kamera yüksekliği hatası (cm), gerçek yükseklik 150 cm")
    ax.set_ylabel("Alan hatası (%)")
    ax.set_title("Panorama modu: alan, kamera yüksekliğinin karesiyle ölçeklenir")
    _kaydet(fig, klasor, "06_panorama_kamera_yuksekligi.png",
            "dogruev_ml.layout.panorama_olcumu ile analitik 4×5 m oda. ±2 cm yükseklik hatası ≈ ±%2,7 alan hatası; "
            "yükseklik AR ile ölçülmeli.")


def test_grafigi(klasor: Path, junit: Path) -> None:
    kok = ET.parse(junit).getroot()
    gecen, kalan = Counter(), Counter()
    for tc in kok.iter("testcase"):
        dosya = tc.get("classname", "").split(".")[1] if "." in tc.get("classname", "") else tc.get("classname")
        (kalan if tc.find("failure") is not None or tc.find("error") is not None else gecen)[dosya] += 1
    dosyalar = sorted(set(gecen) | set(kalan), key=lambda d: -(gecen[d] + kalan[d]))
    y = np.arange(len(dosyalar))
    fig, ax = plt.subplots(figsize=(7, 2.9))
    c = ax.barh(y, [gecen[d] for d in dosyalar], color=RENK[0], height=0.55, label="geçti")
    if sum(kalan.values()):
        ax.barh(y, [kalan[d] for d in dosyalar], left=[gecen[d] for d in dosyalar], color=RENK[1], height=0.55,
                label="kaldı")
        ax.legend(fontsize=8)
    for b in c:
        ax.text(b.get_width() + 0.3, b.get_y() + b.get_height() / 2, f"{int(b.get_width())}", va="center", fontsize=8)
    ax.set_yticks(y, [f"{d}.py" for d in dosyalar], fontsize=9)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Test sayısı")
    toplam = sum(gecen.values()) + sum(kalan.values())
    ax.set_title(f"Backend test takımı: {sum(gecen.values())}/{toplam} geçti")
    _kaydet(fig, klasor, "07_test_ozeti.png", "Gerçek PostgreSQL+PostGIS ve Redis'e karşı (docker compose), pytest.")


if __name__ == "__main__":
    klasor = Path(sys.argv[1])
    klasor.mkdir(parents=True, exist_ok=True)
    rag_grafigi(klasor)
    ajan_grafigi(klasor)
    mape_grafigi(klasor)
    print("tolerans:", tolerans_grafigi(klasor))
    o = bland_altman_grafigi(klasor)
    print("bland-altman oda:", {k: round(v, 3) for k, v in o["ba"].items() if isinstance(v, float)},
          "konut:", {k: round(v, 3) for k, v in o["ba_konut"].items() if isinstance(v, float)},
          "önerilen tolerans:", round(o["onerilen_tolerans"], 3))
    panorama_grafigi(klasor)
    if len(sys.argv) > 2:
        test_grafigi(klasor, Path(sys.argv[2]))
