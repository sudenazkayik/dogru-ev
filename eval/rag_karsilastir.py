"""BM25 ile hibrit RAG'ı (BM25 + gömme, RRF) altın sorgu kümesinde karşılaştırır.

Docker içinde, gömme modeli Ollama'da (ollama pull bge-m3):
    GOMME_MODEL=bge-m3 python /srv/eval/rag_karsilastir.py /out
Çıktı: rag_karsilastirma.json ve 13_rag_bm25_hibrit.png.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import grafikler as gr  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from app.config import get_settings  # noqa: E402
from tests.degerlendirme import rag_metrikleri, rag_sonuclari  # noqa: E402

if __name__ == "__main__":
    klasor = Path(sys.argv[1])
    model = get_settings().gomme_model
    if not model:
        sys.exit("GOMME_MODEL ayarlı değil (ör. GOMME_MODEL=bge-m3).")
    sonuc, satirlar = {}, {}
    for yontem in ("bm25", "hibrit"):
        r = rag_sonuclari(yontem=yontem)
        satirlar[yontem] = r
        sonuc[yontem] = {"genel": rag_metrikleri(r), "eş anlamlı": rag_metrikleri([x for x in r if x["zor"]]),
                         "kaçan": [x["sorgu"] for x in r if x["sira"] is None]}
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))

    etiketler = ["Recall@3 genel", "Recall@3 eş anlamlı", "MRR genel", "MRR eş anlamlı"]
    degerler = {y: [sonuc[y]["genel"]["Recall@3"], sonuc[y]["eş anlamlı"]["Recall@3"],
                    sonuc[y]["genel"]["MRR"], sonuc[y]["eş anlamlı"]["MRR"]] for y in sonuc}
    x = np.arange(len(etiketler))
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    for i, (y, ad) in enumerate([("bm25", "BM25"), ("hibrit", f"Hibrit (BM25 + {model}, RRF)")]):
        c = ax.bar(x + (i - 0.5) * 0.38, degerler[y], 0.38, label=ad, color=gr.RENK[i])
        ax.bar_label(c, fmt="%.2f", fontsize=9, padding=2)
    ax.set_xticks(x, etiketler)
    ax.set_ylim(0, 1.15)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False)
    n, z = len(satirlar["bm25"]), sum(r["zor"] for r in satirlar["bm25"])
    ax.set_title(f"Mevzuat RAG'ı: BM25 ve hibrit ({n} sorgu, {z} eş anlamlı)")
    gr._kaydet(fig, klasor, "13_rag_bm25_hibrit.png", "Kaynak: backend/tests/veri/rag_altin.json; eval/rag_karsilastir.py")
    (klasor / "rag_karsilastirma.json").write_text(json.dumps({"model": model, **sonuc}, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
