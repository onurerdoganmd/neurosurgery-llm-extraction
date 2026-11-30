# -*- coding: utf-8 -*-
"""Alt kategori nitel hata analizi — KÖR okuma tabloları (12 Kasım 2026; kilitli karar 16).

    python analysis/rerun_pilot_500/full_12656/blind_review.py

Yalnız yerel DEID DB + yazı klasöründeki per_annotation.csv okunur; API'ye hiçbir şey gitmez.
Çıktılar NOT METNİ içerir → kaynak repoda kalır: full_12656/blind_review/
  okuma_A1.xlsx, okuma_A2.xlsx   okuyucu tabloları (kim insan / kim model YAZMAZ)
  ANAHTAR_kimlik.csv             körlemeyi açan anahtar — okuma bitene kadar AÇMAYIN
  tasarim.md                     tasarım özeti (metin yok)

Tasarım
  Birim: bir uyumsuz anotasyon (insan alt kodu ≠ model alt kodu). Aynı olay + aynı kod çifti tek madde.
  T (temsili, 100): tüm skorlanan uyumsuzluklardan, A2–A4 anotasyonları (A1 = okuyucu → kendi etiketi yok),
     örüntü örneklemindeki olaylar hariç; hata tipine göre orantılı tabakalı rastgele:
     aynı aile 50 · aynı ana kategori farklı aile 12 · farklı ana kategori 38. Tohum 20261115.
  P (örüntü, 8 tek yönlü çift): review_sample.csv'deki 96 anotasyon (tekilleştirilmiş).
  Okuyucular: A1 = T'nin tamamı + P'nin A1 dışı maddeleri; A2 = P'nin A1 maddeleri (A1 kendi etiketini okumaz)
     + 50 maddelik ortak alt küme (A3/A4 maddelerinden; 25 T + 25 P; A2 kendi etiketini okumaz) → okuyucular arası κ.
  Körleme: iki kod "Kod 1 / Kod 2" olarak madde başına rastgele sırada; anotatör, model gerekçesi, güven gösterilmez.
     Madde sırası okuyucu başına rastgele.
"""
import csv
import importlib.util
import os
import random
import sqlite3
from collections import Counter, defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.environ.get("WRITING_DIR", "llm_notes_haiku55") + r""
DB = os.environ.get("DEID_DATA_DIR", "deid_data") + r"\data\raw\db\full_annotation_FINAL_4annot_20261023_DEID.db"
OUT = os.path.join(HERE, "blind_review")
SEED = 20261115
QUOTA = {"aile": 50, "ana": 12, "capraz": 38}
N_OVERLAP_T, N_OVERLAP_P = 25, 25
XL_MAX = 32000
VERDICTS = ["İKİSİ DE", "KOD 1", "KOD 2", "HİÇBİRİ"]

spec = importlib.util.spec_from_file_location("deep", os.path.join(W, "analysis", "scripts", "06_subcategory_deep.py"))
deep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deep)


def etype(h, m):
    if deep.fam(h) == deep.fam(m):
        return "aile"
    return "ana" if deep.prim(h) == deep.prim(m) else "capraz"


def main():
    tax = {}
    for r in csv.DictReader(open(os.path.join(W, "data", "raw", "taxonomy.csv"), encoding="utf-8")):
        if r["subcategory_code"]:
            tax[r["subcategory_code"]] = r["subcategory_label"]
            deep.PRIM[r["subcategory_code"]] = r["primary_code"]
    rows = list(csv.DictReader(open(os.path.join(W, "analysis", "outputs", "per_annotation.csv"), encoding="utf-8")))
    by_aid = {r["annotation_id"]: r for r in rows}

    # --- P: örüntü örneklemi (mevcut 96, tekilleştir)
    rs = list(csv.DictReader(open(os.path.join(HERE, "review_pairs", "review_sample.csv"), encoding="utf-8-sig")))
    P, seen = [], set()
    for r in rs:
        k = (r["case_id"], r["h_sub"], r["m_sub"])
        if k in seen:
            continue
        seen.add(k)
        aid = [x["annotation_id"] for x in rows if x["case_id"] == r["case_id"] and x["annotator"] == r["annotator"]][0]
        P.append(dict(sample="P", stratum=r["pair"], case_id=r["case_id"], annotator=r["annotator"], aid=aid,
                      h=r["h_sub"], m=r["m_sub"]))
    p_cases = {x["case_id"] for x in P}

    # --- T: temsili örneklem
    rnd = random.Random(SEED)
    pool = defaultdict(list)
    for r in rows:
        h, m = r["h_sub"], r["m_sub"] or "(boş)"
        if h == m or r["annotator"] == "A1" or r["case_id"] in p_cases:
            continue
        pool[etype(h, m)].append(r)
    T = []
    for t, q in QUOTA.items():
        for r in rnd.sample(sorted(pool[t], key=lambda r: int(r["annotation_id"])), q):
            T.append(dict(sample="T", stratum=t, case_id=r["case_id"], annotator=r["annotator"], aid=r["annotation_id"],
                          h=r["h_sub"], m=r["m_sub"] or "(boş)"))
    assert len({x["case_id"] for x in T}) == 100, "T içinde tekrar eden olay"

    # --- madde kimlikleri, körleme
    items = T + P
    order = list(range(len(items)))
    rnd.shuffle(order)
    for n, i in enumerate(order, 1):
        it = items[i]
        it["item"] = "M%03d" % n
        it["human_is"] = rnd.choice([1, 2])
        it["code1"], it["code2"] = (it["h"], it["m"]) if it["human_is"] == 1 else (it["m"], it["h"])

    # --- atama
    ov_T = rnd.sample([x for x in T if x["annotator"] in ("A3", "A4")], N_OVERLAP_T)
    ov_P = rnd.sample([x for x in P if x["annotator"] in ("A3", "A4")], N_OVERLAP_P)
    ov = {x["item"] for x in ov_T + ov_P}
    for x in items:
        x["reader_A1"] = int(x["annotator"] != "A1")
        x["reader_A2"] = int(x["annotator"] == "A1" or x["item"] in ov)
        x["overlap"] = int(x["item"] in ov)
        assert x["reader_A1"] or x["reader_A2"]
        assert not (x["reader_A2"] and x["annotator"] == "A2")

    # --- metin
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    trunc = 0
    for x in items:
        v2, cn = con.execute("SELECT full_text_processed_v2, consultation_note FROM cases WHERE id=?",
                             (int(x["case_id"]),)).fetchone()
        t = (v2 or cn or "").strip().replace(" [sep] ", "\n\n——— [not] ———\n\n")
        if len(t) > XL_MAX:
            t, trunc = t[:XL_MAX] + "\n…[METİN KESİLDİ — tamamı için ANAHTAR'daki case_id ile sorun]", trunc + 1
        x["text"] = t

    os.makedirs(OUT, exist_ok=True)
    lab = lambda c: "%s — %s" % (c, tax.get(c, "(model alt kod vermedi)" if c == "(boş)" else "?"))
    for reader in ("A1", "A2"):
        mine = [x for x in items if x["reader_" + reader]]
        rr = random.Random(SEED + (1 if reader == "A1" else 2))
        rr.shuffle(mine)
        wb = Workbook()
        ws = wb.active
        ws.title = "okuma"
        hdr = ["Madde", "Not metni", "Kod 1", "Kod 2", "KARAR", "Doğru kod (HİÇBİRİ ise, isteğe bağlı)", "Yorum"]
        ws.append(hdr)
        for x in mine:
            ws.append([x["item"], x["text"], lab(x["code1"]), lab(x["code2"]), "", "", ""])
        widths = [8, 110, 30, 30, 13, 28, 35]
        for i, wd in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = wd
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="DDDDDD")
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
            row[4].fill = PatternFill("solid", fgColor="FFF2CC")
        ws.freeze_panes = "B2"
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(VERDICTS), allow_blank=True)
        ws.add_data_validation(dv)
        dv.add("E2:E%d" % (len(mine) + 1))
        ins = wb.create_sheet("YÖNERGE", 0)
        for line in [
            "ALT KATEGORİ NİTEL HATA ANALİZİ — KÖR OKUMA (okuyucu %s, %d madde)" % (reader, len(mine)),
            "",
            "Her maddede aynı olay için iki farklı alt kategori kodu var. Biri bir anotatörün, biri modelin; hangisinin",
            "hangisi olduğu gizlidir ve sıra rastgeledir. Yalnız 'Not metni' sütunundaki metne dayanarak karar verin",
            "(anotatörler ve model yalnız bu metni gördü).",
            "",
            "KARAR (açılır liste):",
            "  İKİSİ DE  — iki kod da metinle savunulabilir (aynı tablonun farklı eksenleri; taksonomi önceliği belirlemiyor)",
            "  KOD 1     — metin Kod 1'i açıkça destekliyor, Kod 2 yanlış ya da açıkça daha zayıf",
            "  KOD 2     — metin Kod 2'yi açıkça destekliyor, Kod 1 yanlış ya da açıkça daha zayıf",
            "  HİÇBİRİ   — iki kod da uygun değil YA DA metin ikisini ayırt etmeye yetmiyor",
            "               (doğru kod belliyse 'Doğru kod' sütununa yazın)",
            "",
            "Kural: kendi klinik pratiğinize göre değil, taksonomi etiketinin tanımına ve metne göre karar verin.",
            "Kararsız kaldığınızda Yorum'a kısaca yazın. Metindeki '——— [not] ———' ayrı notların sınırıdır.",
            "Taksonomi: taxonomy.csv (yazı klasörü data/raw). Tabloyu doldurduktan sonra aynı adla kaydedin.",
        ]:
            ins.append([line])
        ins.column_dimensions["A"].width = 120
        ins["A1"].font = Font(bold=True)
        wb.save(os.path.join(OUT, "okuma_%s.xlsx" % reader))

    with open(os.path.join(OUT, "ANAHTAR_kimlik.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["item", "sample", "stratum", "error_type", "case_id", "annotation_id", "annotator", "human_sub",
                    "model_sub", "code1", "code2", "human_is_code", "reader_A1", "reader_A2", "overlap"])
        for x in sorted(items, key=lambda x: x["item"]):
            w.writerow([x["item"], x["sample"], x["stratum"], etype(x["h"], x["m"]), x["case_id"], x["aid"],
                        x["annotator"], x["h"], x["m"], x["code1"], x["code2"], x["human_is"],
                        x["reader_A1"], x["reader_A2"], x["overlap"]])

    nA1 = sum(x["reader_A1"] for x in items)
    nA2 = sum(x["reader_A2"] for x in items)
    md = ["# Kör okuma tasarımı (metin yok)", "",
          "Betik: `analysis/rerun_pilot_500/full_12656/blind_review.py` · tohum %d · %d madde (T %d + P %d)" % (
              SEED, len(items), len(T), len(P)), "",
          "| | T (temsili) | P (örüntü) | Toplam |", "|---|---:|---:|---:|",
          "| A1 okur | %d | %d | %d |" % (sum(x["reader_A1"] for x in T), sum(x["reader_A1"] for x in P), nA1),
          "| A2 okur | %d | %d | %d |" % (sum(x["reader_A2"] for x in T), sum(x["reader_A2"] for x in P), nA2),
          "| Ortak (κ) | %d | %d | %d |" % (len(ov_T), len(ov_P), len(ov)),
          "| Yalnız A2 (A1'in kendi etiketi) | 0 | %d | %d |" % (sum(x["annotator"] == "A1" for x in P),
                                                              sum(x["annotator"] == "A1" for x in P)), "",
          "- T tabakaları: " + ", ".join("%s %d (havuz %d)" % (t, q, len(pool[t])) for t, q in QUOTA.items()),
          "- T anotatör dağılımı: " + ", ".join("%s %d" % kv for kv in sorted(Counter(x["annotator"] for x in T).items())),
          "- İnsan kodu Kod 1 olan madde: %d / %d" % (sum(x["human_is"] == 1 for x in items), len(items)),
          "- Kesilen metin: %d" % trunc,
          "- Sınırlılık: T, A1 anotasyonlarını içermez (okuyucu kendi etiketini değerlendirmesin diye)."]
    open(os.path.join(OUT, "tasarim.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
