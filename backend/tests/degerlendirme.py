"""Mevzuat RAG'ı ve ilan kontrol ajanının ölçülebilir değerlendirmesi.

Veri: tests/veri/rag_altin.json, tests/veri/ajan_senaryolari.json. Veritabanı gerekmez.
Testler (test_degerlendirme.py) eşikleri, eval/grafikler.py aynı sonuçlardan grafikleri üretir.
"""

import json
from collections import Counter
from pathlib import Path

from app.ajan import gozlem, kural_bulgulari
from app.rag import ara

VERI = Path(__file__).parent / "veri"


def _yukle(ad: str) -> dict:
    return json.loads((VERI / ad).read_text(encoding="utf-8"))


def rag_sonuclari(k: int = 3, yontem: str | None = None) -> list[dict]:
    """Her altın sorgu için doğru bölümün ilk k sonuçtaki sırası (yoksa None). yontem: bm25 | hibrit | ayardan."""
    satirlar = []
    for s in _yukle("rag_altin.json")["sorgular"]:
        basliklar = [p.baslik for p in ara(s["sorgu"], k=k, yontem=yontem)]
        sira = next((i + 1 for i, b in enumerate(basliklar) if b.startswith(s["beklenen"])), None)
        satirlar.append({**s, "zor": s.get("zor", False), "sira": sira, "ilk": basliklar[0] if basliklar else None})
    return satirlar


def rag_metrikleri(satirlar: list[dict]) -> dict:
    n = len(satirlar) or 1
    return {
        "Recall@1": sum(r["sira"] == 1 for r in satirlar) / n,
        "Recall@3": sum(r["sira"] is not None for r in satirlar) / n,
        "MRR": sum(1 / r["sira"] for r in satirlar if r["sira"]) / n,
    }


def senaryo(s: dict, v: dict) -> tuple[dict, dict]:
    """Bir senaryonun gözlemi ve ajanın veri araçları (veritabanı yerine senaryodan)."""
    d = {**v, **{k: s[k] for k in v if k in s}}
    g = gozlem(beyan_net=d["olculen"] or 0, brut=d["brut"], olculen=d["olculen"], net_disi=d["net_disi"],
               bodrum=d["bodrum_uyarisi"], kat_no=d["kat_no"], oda_sayisi=d["oda_sayisi"], metin=s["metin"])
    odalar = [{"oda": "tüm odalar", "m2": d["olculen"], "kaynak": "ar_kose", "net_alana_dahil": True}] if d["olculen"] else []
    odalar += [{**n, "kaynak": "ar_kose", "net_alana_dahil": False} for n in d["net_disi"]]
    araclar = {
        "oda_olcumleri": lambda: odalar,
        "belge_durumu": lambda: {"dogrulanmis_belge": d["brut"] is not None, "brut_m2": d["brut"], "beyan_brut_m2": None},
        "fiyat_karsilastir": lambda: s.get("fiyat") or {"hata": "Bu bölgede karşılaştırma için yeterli emsal ilan yok."},
    }
    return g, araclar


def ajan_sonuclari() -> list[dict]:
    veri = _yukle("ajan_senaryolari.json")
    v = veri["varsayilan"]
    satirlar = []
    for s in veri["senaryolar"]:
        g, _ = senaryo(s, v)
        bulunan = {b["kod"] for b in kural_bulgulari(g)}
        beklenen = set(s["beklenen"])
        satirlar.append({"ad": s["ad"], "bilinen_sinir": s.get("bilinen_sinir", False),
                         "beklenen": beklenen, "bulunan": bulunan, "dogru": bulunan == beklenen})
    return satirlar


def kod_metrikleri(satirlar: list[dict]) -> dict[str, dict]:
    """Bulgu kodu başına kesinlik (precision) ve duyarlılık (recall)."""
    tp, fp, fn = Counter(), Counter(), Counter()
    for r in satirlar:
        for k in r["bulunan"] & r["beklenen"]:
            tp[k] += 1
        for k in r["bulunan"] - r["beklenen"]:
            fp[k] += 1
        for k in r["beklenen"] - r["bulunan"]:
            fn[k] += 1
    kodlar = sorted(set(tp) | set(fp) | set(fn))
    return {k: {"kesinlik": tp[k] / (tp[k] + fp[k]) if tp[k] + fp[k] else 0.0,
                "duyarlilik": tp[k] / (tp[k] + fn[k]) if tp[k] + fn[k] else 0.0,
                "destek": tp[k] + fn[k]} for k in kodlar}
