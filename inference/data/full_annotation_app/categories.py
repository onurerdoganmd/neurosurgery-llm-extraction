"""
Full category hierarchy data for the annotation system.
Sourced from scripts/create_category_key_sheet.py and annotation guidelines.
"""

# Color palette for UI rendering
COLORS = {
    "TRAUMA":    "#FF6B6B",
    "VASC":      "#FF8E72",
    "TUMOR":     "#FFA94D",
    "SPINE_DEG": "#FFD43B",
    "HYDRO":     "#69DB7C",
    "INFECT":    "#38D9A9",
    "FUNC":      "#66D9E8",
    "PEDS":      "#74C0FC",
    "PERIPH":    "#B197FC",
    "OTHER":     "#CED4DA",
}

PRIMARY_CATEGORIES = [
    ("TRAUMA",    "Traumatic Injury",       "Fall, accident, SDH, EDH, skull fracture, traumatic SAH, spinal trauma"),
    ("VASC",      "Cerebrovascular",        "Spontaneous SAH, ICH, aneurysm, AVM, stroke, infarct"),
    ("TUMOR",     "CNS Neoplasm",           "Mass, tumor, metastasis, glioma, meningioma, pituitary"),
    ("SPINE_DEG", "Degenerative Spine",     "Disc herniation, stenosis, spondylolisthesis, radiculopathy"),
    ("HYDRO",     "Hydrocephalus/CSF",      "Hydrocephalus, VP shunt, NPH, shunt malfunction"),
    ("INFECT",    "CNS Infection",          "Meningitis, abscess, empyema, discitis"),
    ("FUNC",      "Functional/Pain",        "Trigeminal neuralgia, hemifacial spasm, movement disorders"),
    ("PEDS",      "Pediatric/Congenital",   "Craniosynostosis, Chiari, myelomeningocele"),
    ("PERIPH",    "Peripheral Nerve",       "Carpal tunnel, ulnar neuropathy, nerve tumor"),
    ("OTHER",     "Other/Non-surgical",     "No neurosurgical pathology, unclear"),
]

PRIMARY_CODES = [code for code, _, _ in PRIMARY_CATEGORIES]

# Alias used by progress_service — priority order list of 10 category strings
CATEGORY_PRIORITY = PRIMARY_CODES

SUBCATEGORIES = {
    "TRAUMA": [
        ("TRAUMA_TBI_MILD",      "Mild TBI (GCS 13-15)"),
        ("TRAUMA_TBI_MOD",       "Moderate TBI (GCS 9-12)"),
        ("TRAUMA_TBI_SEV",       "Severe TBI (GCS 3-8)"),
        ("TRAUMA_SDH_ACUTE",     "Acute SDH (<3 days)"),
        ("TRAUMA_SDH_SUBACUTE",  "Subacute SDH (3-21 days)"),
        ("TRAUMA_SDH_CHRONIC",   "Chronic SDH (>21 days)"),
        ("TRAUMA_EDH",           "Epidural Hematoma"),
        ("TRAUMA_SAH",           "Traumatic SAH"),
        ("TRAUMA_CONTUSION",     "Contusion/DAI"),
        ("TRAUMA_SKULL",         "Skull Fracture"),
        ("TRAUMA_SPINE_CERV",    "Cervical Spine Injury"),
        ("TRAUMA_SPINE_THOR",    "Thoracic Spine Injury"),
        ("TRAUMA_SPINE_LUMB",    "Lumbar Spine Injury"),
        ("TRAUMA_SCI",           "Spinal Cord Injury"),
        ("TRAUMA_PENETRATING",   "Penetrating Injury"),
    ],
    "VASC": [
        ("VASC_SAH_ANEUR",     "Aneurysmal SAH"),
        ("VASC_SAH_NONANEUR",  "Non-aneurysmal SAH"),
        ("VASC_ANEUR_UNRUPT",  "Unruptured Aneurysm"),
        ("VASC_ICH_HYPERT",    "Hypertensive ICH"),
        ("VASC_ICH_LOBAR",     "Lobar ICH"),
        ("VASC_ICH_INFRATENT", "Infratentorial ICH"),
        ("VASC_AVM",           "AVM"),
        ("VASC_DAVF",          "Dural AV Fistula"),
        ("VASC_CAVERNOMA",     "Cavernous Malformation"),
        ("VASC_STROKE_LVO",    "Large Vessel Occlusion"),
        ("VASC_STROKE_OTHER",  "Other Ischemic Stroke"),
        ("VASC_MOYA",          "Moyamoya Disease"),
        ("VASC_DISSECTION",    "Arterial Dissection"),
    ],
    "TUMOR": [
        ("TUMOR_GLIOMA_LG",    "Low-Grade Glioma (WHO 1-2)"),
        ("TUMOR_GLIOMA_HG",    "High-Grade Glioma (WHO 3-4)"),
        ("TUMOR_GBM",          "Glioblastoma (IDH-wildtype)"),
        ("TUMOR_MENING",       "Meningioma"),
        ("TUMOR_PITUIT",       "Pituitary Adenoma"),
        ("TUMOR_SCHWAN",       "Schwannoma"),
        ("TUMOR_META_SINGLE",  "Single Brain Metastasis"),
        ("TUMOR_META_MULT",    "Multiple Brain Metastases"),
        ("TUMOR_META_SPINE",   "Spinal Metastasis"),
        ("TUMOR_SKULL_BASE",   "Skull Base Tumor"),
        ("TUMOR_SPINE_PRIM",   "Primary Spinal Tumor"),
        ("TUMOR_INTRAVENT",    "Intraventricular Tumor"),
        ("TUMOR_PEDIATRIC",    "Pediatric Brain Tumor"),
    ],
    "SPINE_DEG": [
        ("SPINE_CERV_DISC",   "Cervical Disc Herniation"),
        ("SPINE_CERV_STEN",   "Cervical Stenosis"),
        ("SPINE_CERV_MYEL",   "Cervical Myelopathy"),
        ("SPINE_LUMB_DISC",   "Lumbar Disc Herniation"),
        ("SPINE_LUMB_STEN",   "Lumbar Stenosis"),
        ("SPINE_FORAM_STEN",  "Foraminal Stenosis"),
        ("SPINE_SPONDY",      "Spondylolisthesis"),
        ("SPINE_THOR_DISC",   "Thoracic Disc Herniation"),
        ("SPINE_INSTAB",      "Spinal Instability"),
        ("SPINE_FACET",       "Facet Arthropathy"),
        ("SPINE_ADJACENT",    "Adjacent Segment Disease"),
    ],
    "HYDRO": [
        ("HYDRO_NPH",         "Normal Pressure Hydrocephalus"),
        ("HYDRO_OBSTRUCT",    "Obstructive Hydrocephalus"),
        ("HYDRO_COMM",        "Communicating Hydrocephalus"),
        ("HYDRO_ACUTE",       "Acute Hydrocephalus"),
        ("HYDRO_SHUNT_MAL",   "Shunt Malfunction"),
        ("HYDRO_SHUNT_INF",   "Shunt Infection"),
        ("HYDRO_ETV_FAIL",    "ETV Failure"),
        ("HYDRO_IIH",         "Idiopathic Intracranial Hypertension"),
        ("HYDRO_CSF_LEAK",    "CSF Leak"),
        ("HYDRO_SLIT_VENT",   "Slit Ventricle Syndrome"),
        ("HYDRO_CONG",        "Congenital Hydrocephalus"),
    ],
    "INFECT": [
        ("INFECT_ABSCESS_BRAIN",     "Brain Abscess"),
        ("INFECT_ABSCESS_EPID_CRAN", "Cranial Epidural Abscess"),
        ("INFECT_ABSCESS_EPID_SPIN", "Spinal Epidural Abscess"),
        ("INFECT_EMPYEMA",           "Subdural Empyema"),
        ("INFECT_MENING_BACT",       "Bacterial Meningitis"),
        ("INFECT_MENING_OTHER",      "Other Meningitis"),
        ("INFECT_VENTRIC",           "Ventriculitis"),
        ("INFECT_DISCITIS",          "Discitis/Osteomyelitis"),
        ("INFECT_DEVICE",            "Device-Related Infection"),
        ("INFECT_POSTOP",            "Post-Operative Infection"),
        ("INFECT_ENCEPH",            "Encephalitis"),
    ],
    "FUNC": [
        ("FUNC_TN1",          "Trigeminal Neuralgia Type 1 (>50% episodic)"),
        ("FUNC_TN2",          "Trigeminal Neuralgia Type 2 (>50% constant)"),
        ("FUNC_TN_SYMP",      "Symptomatic TN (MS-related)"),
        ("FUNC_TN_NEUROPATH", "Trigeminal Neuropathic Pain"),
        ("FUNC_HFS",          "Hemifacial Spasm"),
        ("FUNC_GPN",          "Glossopharyngeal Neuralgia"),
        ("FUNC_MOVE_DIS",     "Movement Disorder (DBS candidate)"),
        ("FUNC_EPILEPSY",     "Epilepsy Surgery"),
        ("FUNC_PAIN_CHRONIC", "Chronic Pain Syndrome"),
        ("FUNC_SPASTICITY",   "Spasticity (ITB candidate)"),
    ],
    "PEDS": [
        ("PEDS_CRANIO_SAGI",  "Sagittal Craniosynostosis"),
        ("PEDS_CRANIO_CORON", "Coronal Craniosynostosis"),
        ("PEDS_CRANIO_METOP", "Metopic Craniosynostosis"),
        ("PEDS_CRANIO_LAMB",  "Lambdoid Craniosynostosis"),
        ("PEDS_CRANIO_SYND",  "Syndromic Craniosynostosis"),
        ("PEDS_CHIARI_1",     "Chiari Malformation Type 1"),
        ("PEDS_CHIARI_2",     "Chiari Malformation Type 2"),
        ("PEDS_MMC",          "Myelomeningocele"),
        ("PEDS_TETHER",       "Tethered Cord"),
        ("PEDS_ENCEPH",       "Encephalocele"),
        ("PEDS_ARACHNOID",    "Arachnoid Cyst"),
        ("PEDS_LIPOMA",       "Spinal Lipoma"),
        ("PEDS_DERMOID",      "Dermoid/Epidermoid"),
        ("PEDS_HYDRO_CONG",   "Congenital Hydrocephalus"),
    ],
    "PERIPH": [
        ("PERIPH_CTS",          "Carpal Tunnel Syndrome"),
        ("PERIPH_CUBITAL",      "Cubital Tunnel Syndrome"),
        ("PERIPH_GUYON",        "Guyon's Canal Syndrome"),
        ("PERIPH_THORACIC",     "Thoracic Outlet Syndrome"),
        ("PERIPH_BRACHIAL",     "Brachial Plexus Injury"),
        ("PERIPH_TUMOR",        "Peripheral Nerve Tumor"),
        ("PERIPH_TRAUMA_MILD",  "Nerve Injury - Mild (Sunderland 1-2)"),
        ("PERIPH_TRAUMA_SEV",   "Nerve Injury - Severe (Sunderland 3-5)"),
        ("PERIPH_PERONEAL",     "Peroneal Nerve Palsy"),
        ("PERIPH_MERALGIA",     "Meralgia Paresthetica"),
        ("PERIPH_TARSAL",       "Tarsal Tunnel Syndrome"),
    ],
    "OTHER": [
        ("OTHER_NONSURG",     "Non-Surgical Consultation"),
        ("OTHER_NORMAL",      "Normal Findings"),
        ("OTHER_UNCLEAR",     "Unclear Diagnosis"),
        ("OTHER_NEURO_ONLY",  "Neurology-Only Condition"),
        ("OTHER_FOLLOWUP",    "Follow-up Visit"),
        ("OTHER_SECOND_OPIN", "Second Opinion"),
    ],
}

# Turkish key terms per category (for text highlighting)
TURKISH_TERMS = {
    "TRAUMA":    ["travma", "düşme", "kaza", "darp", "kırık", "hematom", "sdh", "edh", "kontüzyon"],
    "VASC":      ["kanama", "anevrizma", "avm", "inme", "sak", "isk", "iskemik", "hemoraji"],
    "TUMOR":     ["tümör", "kitle", "metastaz", "gliom", "menenjiom", "lezyon", "neoplazi"],
    "SPINE_DEG": ["disk", "herni", "stenoz", "bel ağrısı", "boyun ağrısı", "radikülopati", "spondilolistezis"],
    "HYDRO":     ["hidrosefali", "şant", "bos", "nph", "kibas", "ventrikül"],
    "INFECT":    ["enfeksiyon", "apse", "menenjit", "ampiyem", "diskit", "ateş"],
    "FUNC":      ["nevralji", "ağrı", "spazm", "hareket bozukluğu", "trigeminal"],
    "PEDS":      ["kraniyosinostoz", "chiari", "meningomiyelosel", "konjenital"],
    "PERIPH":    ["karpal tünel", "ulnar", "periferik sinir", "nöropati"],
    "OTHER":     [],
}


def get_primary_dict():
    """Return dict of primary_code -> {name, description, color}."""
    return {
        code: {"name": name, "description": desc, "color": COLORS[code]}
        for code, name, desc in PRIMARY_CATEGORIES
    }


def get_subcategories_for(primary_code: str):
    """Return list of (code, description) for a primary category."""
    return SUBCATEGORIES.get(primary_code, [])


def get_all_subcategory_codes():
    """Return flat set of all subcategory codes."""
    codes = set()
    for subs in SUBCATEGORIES.values():
        for code, _ in subs:
            codes.add(code)
    return codes


def get_hierarchy_json():
    """Return full hierarchy as JSON-serializable dict for the frontend."""
    result = {}
    for code, name, desc in PRIMARY_CATEGORIES:
        result[code] = {
            "name": name,
            "description": desc,
            "color": COLORS[code],
            "subcategories": [
                {"code": sc, "description": sd}
                for sc, sd in SUBCATEGORIES.get(code, [])
            ],
        }
    return result
