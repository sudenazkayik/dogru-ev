"""İlan kontrol ajanının LLM katmanını gerçek modelle ölçer (Sprint 1 bitti tanımı).

Docker içinde, .env'deki LLM ayarlarıyla (README "Değerlendirme ve grafikler"):
    python /srv/eval/llm_degerlendirme.py /out [etiket]      (etiket: ör. 7b_istem2; dosya adlarına eklenir)

Her senaryo için korumalı yol (ajan.llm_degerlendir) çalışır: geçerli JSON mu, mevzuat_ara aracı çağrıldı mı,
sayı sadakati denetiminden geçti mi, kullanıcının sonunda gördüğü açıklama, süre. "bilinen_sinir" senaryolarında ek bulgular elle değerlendirilmek
üzere JSON'a yazılır. Çıktı: llm_<etiket>.json ve 12_llm_<etiket>.png.
"""

import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
import grafikler as gr  # noqa: E402  (grafik stili)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from app import ajan  # noqa: E402
from app.config import get_settings  # noqa: E402
from tests.degerlendirme import _yukle, senaryo  # noqa: E402

def calistir() -> list[dict]:
    veri = _yukle("ajan_senaryolari.json")
    v = veri["varsayilan"]
    gercek_sohbet = ajan._sohbet
    sonuc = []
    for s in veri["senaryolar"]:
        g, araclar = senaryo(s, v)
        bulgular = ajan.kural_bulgulari(g)
        if g["metin"]["talimat"]:  # üründe olduğu gibi: talimatlı metin modele gitmez
            sonuc.append({"ad": s["ad"], "llm_atlandi": True})
            print(f"ATLA          {s['ad']}")
            continue
        gorulen: list[list[dict]] = []

        def izle(mesajlar, araclar_):
            gorulen.append(list(mesajlar))
            return gercek_sohbet(mesajlar, araclar_)

        ajan._sohbet = izle
        bas = time.perf_counter()
        satir = {"ad": s["ad"], "metin": s["metin"], "bilinen_sinir": s.get("bilinen_sinir", False),
                 "kural_bulgulari": [b["kod"] for b in bulgular]}
        kural_aciklama = " ".join(b["mesaj"] for b in bulgular) or "Çelişki bulunmadı."
        try:
            llm_aciklama, ek, iz = ajan.llm_degerlendir(g, bulgular, s["metin"], araclar)
            satir.update(gecerli=True, denetimden_gecti=True, llm_aciklamasi_kullanildi=llm_aciklama is not None,
                         aciklama=llm_aciklama or kural_aciklama, ek_bulgular=ek,
                         araclar=[i["arac"] for i in iz])
        except ValueError as e:
            # dayanaksız sayı (denetim reddi) ya da bozuk JSON: kullanıcı kural açıklamasını görür
            satir.update(gecerli="dayanaksız sayı" in str(e), denetimden_gecti=False, llm_aciklamasi_kullanildi=False,
                         aciklama=kural_aciklama, ek_bulgular=[], hata=str(e))
        except (httpx.HTTPError, KeyError) as e:
            satir.update(gecerli=False, denetimden_gecti=False, hata=f"{type(e).__name__}: {e}")
        finally:
            ajan._sohbet = gercek_sohbet
        satir["sure_sn"] = round(time.perf_counter() - bas, 2)
        mesajlar = gorulen[-1] if gorulen else []
        satir["arac_cagrisi"] = sum(1 for m in mesajlar if m.get("role") == "tool")
        sonuc.append(satir)
        print(f"{'OK ' if satir['gecerli'] else 'HATA'} {satir['sure_sn']:5.1f} sn  araç={satir['arac_cagrisi']}  {s['ad']}")
    return sonuc


def grafik(sonuc: list[dict], klasor: Path, model: str, etiket: str) -> dict:
    sonuc = [r for r in sonuc if not r.get("llm_atlandi")]
    n = len(sonuc)
    gecerli = [r for r in sonuc if r["gecerli"]]
    sinir = [r for r in sonuc if r["bilinen_sinir"]]
    ozet = {
        "Geçerli JSON": len(gecerli) / n,
        "Mevzuat aracını kullandı": sum(r["arac_cagrisi"] > 0 for r in sonuc) / n,
        "Sayı denetiminden geçti": sum(r["denetimden_gecti"] for r in gecerli) / max(len(gecerli), 1),
        "Bilinen sınırda ek bulgu yazdı": sum(bool(r.get("ek_bulgular")) for r in sinir) / max(len(sinir), 1),
    }
    sureler = np.array([r["sure_sn"] for r in sonuc])
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    c = ax.barh(list(ozet), list(ozet.values()), color=gr.RENK[0], height=0.55)
    gr._cubuk_etiket(ax, c, "{:.0%}")
    ax.invert_yaxis()
    ax.set_xlim(0, 1.12)
    ax.grid(axis="y", visible=False)
    ax.set_title(f"LLM katmanı ({model}), {n} senaryo")
    gr._kaydet(fig, klasor, f"12_llm_{etiket}.png",
               f"Yanıt süresi: ortanca {np.median(sureler):.1f} sn, en uzun {sureler.max():.1f} sn (Apple M5, yerel Ollama). "
               f"'Bilinen sınır' ek bulguları\nelle doğrulanmalıdır: llm_{etiket}.json. "
               "Kaynak: backend/tests/veri/ajan_senaryolari.json")
    return {**ozet, "sure_ortanca_sn": float(np.median(sureler)), "sure_en_uzun_sn": float(sureler.max())}


if __name__ == "__main__":
    klasor = Path(sys.argv[1])
    s = get_settings()
    if s.llm_saglayici != "openai_uyumlu":
        sys.exit("LLM_SAGLAYICI=openai_uyumlu değil; .env'deki LLM ayarlarına bakın.")
    sonuc = calistir()
    etiket = sys.argv[2] if len(sys.argv) > 2 else "degerlendirme"
    ozet = grafik(sonuc, klasor, s.llm_model, etiket)
    (klasor / f"llm_{etiket}.json").write_text(
        json.dumps({"model": s.llm_model, "ozet": ozet, "senaryolar": sonuc}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ozet, ensure_ascii=False, indent=2))
