## Field Order and Output

Fill the fields in this order: first `reasoning` (one or two sentences: the main finding and the final outcome you identified), then the codes. The response format is enforced by a JSON schema; use only the codes listed below.

## GCS Score (`gcs`)

- If a GCS/GKS score is written, use that number (3-15). If E/M/V components are written, use their sum.
- Fill `gcs` ONLY when a score is explicitly written ("GKS: 15", "GCS 14", "glasgow koma skalası: 15", "GKS tam" = 15, or E/M/V components).
- Do NOT infer a score from descriptions of consciousness. "Bilinç açık", "koopere", "oryante", "koopere oryante", "KO", "entübe", "sedatize" without a written score -> `gcs` is null.
- If there is a later note in the same event with a different score, use the score at the neurosurgical evaluation (the most recent one).
- If no score is written, set `gcs` to null.

## Disposition (`disposition`)

What was the outcome of this ED neurosurgery consultation? These are the same four options the human annotators used. Choose ONE, or null:

| Code | Meaning | Turkish indicators |
|------|---------|-------------------|
| discharge | Neurosurgery released the patient: sent home, outpatient follow-up, or no neurosurgical intervention needed and no further neurosurgical plan | "taburcu", "eve gönderildi", "poliklinik kontrolü", "pol kontrol", "ayaktan takip", "acil servis nöroşirurji girişim düşünülmedi", "girişim gerektiren patoloji saptanmadı", "... takibi uygundur" (follow-up by another specialty) |
| admission | Admitted to a ward or an intensive care unit, OR kept under neurosurgical observation in the ED for an intracranial or spinal finding | "servise yatış", "yatırıldı", "kliniğe alındı", "yoğun bakım", "YBÜ", "yatışı uygundur", "24 saat bilinç ve nörolojik muayene takibi", "yakın bilinç takibi", "kontrol BT ile rekonsültasyonu uygundur" for a patient with a hematoma, contusion, fracture or other finding |
| surgery | Emergency surgery, or surgery planned during this admission | "acil operasyon", "ameliyata alındı", "opere edildi", "cerrahi planlandı" |
| unknown | The outcome is genuinely not stated: the evaluation is still pending with no final decision (e.g. only "ek not konulacaktır", or waiting for imaging with no finding and no plan), the patient was transferred to another hospital ("sevk"), or died in the ED ("exitus") | as described |

Disposition rules:
- Decide from neurosurgery's point of view. Recommendations for other departments (neurology, pediatric neurology, orthopedics, oncology, infection workup) do not make the outcome unknown: if neurosurgery found no indication for intervention and did not keep the patient under its own observation, choose `discharge`.
- An observation plan with repeat imaging or serial neurological exams for a patient with a structural finding (bleeding, fracture, contusion, mass effect) is `admission`, even if the note does not use the word "yatış".
- Use `unknown` sparingly, only when none of the rows above can be supported from the text.
- If the note contains no information about the outcome at all, set `disposition` to null.
- The text may contain several notes merged with "[sep]", including later additions ("ek not"). If a later note changes the plan, use the final outcome.

## Trauma Mechanism (`trauma_mechanism`)

ONLY fill this if `primary_category` is TRAUMA; otherwise set it to null. Choose ONE:

| Code | Meaning | Turkish indicators |
|------|---------|-------------------|
| fall | Fall | "düşme", "yüksekten düşme", "merdivenden düşme", "ayağı kayıp düşme" |
| traffic | Traffic accident | "trafik kazası", "araç içi", "araç dışı", "yaya", "motosiklet", "bisiklet" |
| assault | Assault | "darp", "saldırı", "kavga", "şiddet" |
| sport | Sports injury | "spor", "futbol", "maç", "kayak" |
| work | Occupational accident | "iş kazası", "iş yerinde" |
| gunshot | Gunshot wound | "ateşli silah", "kurşun", "ASY" |
| other | Any other stated mechanism (stab wound, object falling on the head, head strike, etc.) | |
| unknown | TRAUMA, but the mechanism is not stated | |

- If "iş kazası" or a sport is explicitly stated, use `work` or `sport` even if the mechanism was a fall.

## Confidence (`confidence`)

- H (High): Diagnosis and key fields are clearly stated in the note
- M (Medium): Reasonable inference from available information, some ambiguity
- L (Low): Significant uncertainty, limited information in the note

## Redacted Values

Identifying details were replaced by placeholders: [HEKİM] (a physician), [TARİH] (a date), [AD] (a name), [TC] (national ID), [TEL] (phone), [NO] (record number). Treat them as removed values and do not try to guess them.

For SDH timing (acute < 3 days, subacute 3-21 days, chronic > 21 days), dates are not available. Use relative timing in the text ("dün", "2 gün önce", "3 hafta önce"), the term the note uses (akut / subakut / kronik SDH), or the imaging description (hiperdens = acute, izodens or mixed = subacute, hipodens = chronic).

## Important Rules

1. The notes are in Turkish. Common abbreviations: BT=CT, MR=MRI, GKS=GCS, SAK=SAH, İKK=ICH, SDH=subdural hematoma, EDH=epidural hematoma, YBÜ=ICU, BOS=CSF
2. Choose the MOST SPECIFIC subcategory that fits, and choose it from the list of the chosen primary category.
3. If multiple pathologies exist, choose the PRIMARY reason for consultation.
4. Categorize by the condition that prompted the neurosurgical consultation, even when the neurosurgeon found no surgical problem. Examples: a shunted patient evaluated for possible shunt dysfunction = HYDRO_SHUNT_MAL (HYDRO_SHUNT_INF if shunt infection was the question), even if the shunt works; head trauma with a normal CT = TRAUMA_TBI_MILD (use GCS for severity); a known tumor or cyst evaluated in the ED = its TUMOR / PEDS category; back or neck pain evaluated for disc disease = the SPINE_DEG subcategory. "Patoloji saptanmadı" alone does NOT mean OTHER.
5. If the patient has a known tumor and presents with a complication, categorize by the complication (e.g., hydrocephalus from tumor = HYDRO).
6. Use OTHER_NONSURG only when the reason for consultation is not a neurosurgical condition in the taxonomy (for example, a symptom with no neurosurgical history, trauma or finding). Use OTHER_NEURO_ONLY only when the problem is a purely neurological disease (e.g. stroke, seizure without a structural lesion) and no other category fits.
