# -*- coding: utf-8 -*-
"""Alt kategori kör uzman okumasını yazı klasörüne metinsiz veri olarak aktarır (17 Kasım 2026).

    python analysis/rerun_pilot_500/full_12656/export_blind_review.py

Kaynak: blind_review/ANAHTAR_kimlik.csv, A1_acik.csv, A2_acik.csv (1. tur), okuma_UZ_sonuc_*.csv (A2 2. tur).
Okuyucular (yazı klasöründe R1/R2): R1 = kaynak dosyalarda "A1" = Annotator 1 (kullanıcı); R2 = kaynak dosyalarda "A2" =
ana anotasyona katılmamış uzman nöroşirürjiyen (Annotator 2 DEĞİL; kullanıcı, 17 Kasım).
Süreç: 1. turda A1 ve A2 bağımsız, kör okudu (50 ortak madde). Okuma yönergesi A2'ye yeniden açıklandıktan sonra
A2, uyuşmayan 27 ortak maddeyi yeniden, kör (A1'in kararı ve insan/model kimliği gösterilmeden, yeni sırayla) okudu.
Nihai: A1 = A2 (1. tur) → o karar; uyuşmazlıkta A2 2. tur A1 ile aynıysa → o karar; hâlâ farklıysa → 'joint' (A1+A2 ortak karar),
JOINT sözlüğünden; boşsa 'pending'. Tek okuyuculu maddeler: o okuyucunun kararı.
Not metni ve serbest yorum AKTARILMAZ.
Hedef: llm_notes_haiku55/data/raw/blind_review/blind_review_items.csv; CHECKSUMS.md5 yenilenir.
"""
import csv, hashlib, os
HERE = os.path.dirname(os.path.abspath(__file__)); BR = os.path.join(HERE, "blind_review")
RAW = os.environ.get("WRITING_DIR", "llm_notes_haiku55") + r"\data\raw"; OUT = os.path.join(RAW, "blind_review")
EN = {"INSAN": "human", "MODEL": "model", "IKISI": "both", "HICBIRI": "neither"}
JOINT = {"M014": "IKISI", "M080": "INSAN", "M133": "IKISI"}   # kullanıcı (A1+A2), 17 Kasım 2026; madde -> nihai (A1 + A2 ortak karar; 2. turdan sonra hâlâ farklı olan 3 madde: M014, M080, M133)

def rd(f): return list(csv.DictReader(open(os.path.join(BR, f), encoding="utf-8-sig")))

# 23 Nov 2026 — R2 independent reading of the remaining main-sample items (R2T75) and the joint consensus session (CONS25).
# Source-coded (both/human/model/neither) via the private A/B keys; see score_r2_t75.py / score_consensus.py.
def _src(j, hc):
    return {"BOTH": "both", "NEITHER": "neither"}.get(j) or ("human" if j[-1] == hc else "model")
_R = os.path.join(BR, "r2_remaining75")
_K = {r["item"]: r for f in ("PRIVATE_key_R2_T75.csv", "PRIVATE_key_CONS_joint6.csv") for r in rd(os.path.join("r2_remaining75", f))}
R2T75 = {r["item"]: _src(r["judgment"], _K[r["item"]]["human_code"]) for r in rd(os.path.join("r2_remaining75", "okuma_R2T75_FINAL_20261123_2049.csv"))}
CONS = {}
for r in rd(os.path.join("r2_remaining75", "okuma_CONS25_FINAL_20261123_2115.csv")):
    CONS[r["item"]] = {"both": "IKISI", "human": "INSAN", "model": "MODEL", "neither": "HICBIRI"}[_src(r["judgment"], _K[r["item"]]["human_code"])]
def main():
    key = rd("ANAHTAR_kimlik.csv"); a1 = {r["item"]: r["verdict"] for r in rd("A1_acik.csv")}; a2 = {r["item"]: r["verdict"] for r in rd("A2_acik.csv")}
    k = {r["item"]: r for r in key}
    uz = {}
    for r in rd("okuma_UZ_sonuc_20261117_2021.csv"):
        v = r["karar"]
        uz[r["madde"]] = ("INSAN" if v[-1] == k[r["madde"]]["human_is_code"] else "MODEL") if v in ("KOD 1", "KOD 2") else {"İKİSİ DE": "IKISI", "HİÇBİRİ": "HICBIRI"}[v]
    rows = []
    for r in key:
        i = r["item"]; v1, v2, v3 = a1.get(i, ""), a2.get(i, ""), uz.get(i, "")
        if v1 and v2:
            if v1 == v2: fin, src = v1, "agree_round1"
            elif v3 == v1: fin, src = v1, "agree_after_reread"
            elif i in JOINT: fin, src = JOINT[i], "joint_decision"
            else: fin, src = "", "pending"
        else: fin, src = v1 or v2, "single_reader_R1" if v1 else "single_reader_R2"
        v4 = ""
        if r["sample"] == "T" and not v2:   # 23 Nov 2026: R2 read the remaining main-sample items; disagreements + unread -> joint consensus
            v4 = R2T75.get(i, "")
            if v4 and v4 == EN[v1]: fin, src = v1, "agree_independent"
            elif v4: fin, src = CONS[i], "consensus"
            else: fin, src = CONS[i], "joint_review"
        rows.append({"item": i, "sample": r["sample"], "stratum": r["stratum"], "case_id": r["case_id"], "annotation_id": r["annotation_id"],
                     "annotator": r["annotator"], "human_sub": r["human_sub"], "model_sub": r["model_sub"], "human_is_code": r["human_is_code"],
                     "read_R1": r["reader_A1"], "read_R2": r["reader_A2"], "overlap": r["overlap"],
                     "R1_round1": EN.get(v1, ""), "R2_round1": EN.get(v2, ""), "R2_round2": EN.get(v3, ""), "R2_remaining": v4,
                     "final": EN.get(fin, fin), "final_source": src})
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "blind_review_items.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    from collections import Counter
    print("blind_review_items.csv", len(rows), "satır;", dict(Counter(r["final_source"] for r in rows)))
    lines = []
    for root, _, files in os.walk(RAW):
        for fn in sorted(files):
            if fn != "CHECKSUMS.md5":
                p = os.path.join(root, fn)
                lines.append("%s  %s" % (hashlib.md5(open(p, "rb").read()).hexdigest(), os.path.relpath(p, RAW).replace("\\", "/")))
    open(os.path.join(RAW, "CHECKSUMS.md5"), "w", encoding="utf-8", newline="\n").write("\n".join(sorted(lines, key=lambda s: s[34:])) + "\n")
    print("CHECKSUMS.md5: %d dosya" % len(lines))

if __name__ == "__main__":
    main()
