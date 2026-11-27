"""Değerlendirme kümeleri üzerinde eşik testleri: RAG getirme isabeti ve ajan kural katmanı."""

from tests.degerlendirme import ajan_sonuclari, rag_metrikleri, rag_sonuclari


def test_rag_dogrudan_sorgular_ilk_uc_sonucta():
    satirlar = [r for r in rag_sonuclari() if not r["zor"]]
    kacan = [r["sorgu"] for r in satirlar if r["sira"] is None]
    assert not kacan, kacan


def test_rag_genel_isabet():
    m = rag_metrikleri(rag_sonuclari())
    assert m["Recall@3"] >= 0.85 and m["MRR"] >= 0.75, m


def test_ajan_senaryolari():
    hatali = [(r["ad"], r["beklenen"], r["bulunan"]) for r in ajan_sonuclari()
              if not r["bilinen_sinir"] and not r["dogru"]]
    assert not hatali, hatali


def test_bilinen_sinirlar_hala_sinir():
    """Kural katmanı bunları bilerek kaçırır (LLM katmanına bırakılır). Biri düzelirse JSON'daki işaret kaldırılmalı."""
    duzelen = [r["ad"] for r in ajan_sonuclari() if r["bilinen_sinir"] and r["dogru"]]
    assert not duzelen, duzelen
