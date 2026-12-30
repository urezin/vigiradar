"""Curated reference data behind /countries, /market-access, /frameworks and /legislation.

Rules for editing (these pages are sold as reference material):
  * every fact carries a source key from SOURCES; no source, no fact;
  * a field nobody has checked stays empty and the page says "Not yet reviewed";
  * change REVIEWED whenever the content is re-checked against the sources.
"""
from __future__ import annotations

REVIEWED = "2026-12-30"

SOURCES = {
    "efpia-members": ("EFPIA: membership", "https://www.efpia.eu/about-us/membership/"),
    "efpia-meals": ("EFPIA: meals and drinks scorecard, updated 18 Nov 2026",
                    "https://www.efpia.eu/media/fb1ecnxc/scorecard_meals_and_drinks_20261118.pdf"),
    "efpia-code": ("EFPIA Code of Practice, consolidated version 2026",
                   "https://www.efpia.eu/media/uzqpperi/efpia-code-of-practice-2026.pdf"),
    "efpia-national": ("EFPIA: national codes", "https://www.efpia.eu/relationships-code/national-codes/"),
    "ema-nca": ("EMA: national competent authorities (human)",
                "https://www.ema.europa.eu/en/partners-networks/eu-partners/eu-member-states/national-competent-authorities-human"),
    "ema-npl": ("EMA: publication of the new EU pharmaceutical legislation, 3 Dec 2026",
                "https://www.ema.europa.eu/en/news/ema-welcomes-publication-new-eu-pharmaceutical-legislation"),
    "crowell-npl": ("Crowell & Moring: implementation timeline of the EU pharma package",
                    "https://www.crowell.com/en/insights/client-alerts/the-new-eu-pharma-package-has-been-published-what-does-it-entail-and-what-comes-next"),
    "ec-hta": ("European Commission: implementation of the HTA Regulation",
               "https://health.ec.europa.eu/health-technology-assessment/implementation-regulation-health-technology-assessment_en"),
    "htar": ("Regulation (EU) 2021/2282 on health technology assessment",
             "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32021R2282"),
    "cup-hta": ("Cambridge University Press: article on the HTA Regulation's scope and dates",
                "https://www.cambridge.org/core/product/A2C8BEE677F3566E63EFBCE07557AD16/core-reader"),
    "who-payer": ("WHO Europe: payer policies to support innovation and access",
                  "https://iris.who.int/server/api/core/bitstreams/dc497a7c-50e3-4a02-9824-65fdf7ad2d71/content"),
    "ppri-2018": ("PPRI Report 2018", "https://ppri.goeg.at/sites/ppri.goeg.at/files/inline-files/PPRI%20Report2018_final.pdf"),
    "ppri-de": ("PPRI Pharma Brief: Germany 2025", "https://ppri.goeg.at/system/files/inline-files/PPRI_Pharma_Brief_DE_2025_bf.pdf"),
    "ppri-cy": ("PPRI Pharma Brief: Cyprus 2021", "https://jasmin.goeg.at/id/eprint/1850/1/PPRI_Pharma_Brief_Cyprus_2021_final_bf.pdf"),
    "oecd-cy": ("OECD: Cyprus country health profile 2025",
                "https://www.oecd.org/content/dam/oecd/en/publications/reports/2025/12/country-health-profile-2025-country-notes_7e72146d/cyprus_774c36d5/f96354d2-en.pdf"),
    "obs-cy": ("European Observatory: Cyprus, regulation of services and goods",
               "https://eurohealthobservatory.who.int/monitors/health-systems-monitor/countries-hspm/hspm/cyprus2025/organization-and-governance/regulation"),
    "who-cy": ("WHO: Cyprus health system summary 2026", "https://iris.who.int/server/api/core/bitstreams/a2d08b08-91a2-447e-a023-b81fff85b6fa/content"),
    "law-cy": ("Harris Kyriakides: Cyprus drug and device law, 2023",
               "https://www.harriskyriakides.law/wp-content/uploads/2023/04/DMDL23_Chapter_6_Cyprus_compressed.pdf"),
    "hl-2025": ("Hogan Lovells: market access in Europe, Aug 2025",
                "https://www.hlc.com/-/media/hogan-lovells/pdf/2025-pdfs/market-access_reimbursment-and-pricing-in-europe_august-2025.pdf"),
}

# code: (name, flag, medicines agency, agency site, EFPIA association, F=full / A=affiliate, meal limit)
# An empty meal limit means the scorecard gives several figures or none: the page sends readers to it.
_C = {
    "AT": ("Austria", "🇦🇹", "BASG", "https://www.basg.gv.at", "FCIO", "F", ""),
    "BE": ("Belgium", "🇧🇪", "FAMHP", "https://www.famhp.be", "pharma.be", "F", ""),
    "BG": ("Bulgaria", "🇧🇬", "Bulgarian Drug Agency (BDA)", "https://www.bda.bg", "ARPharM", "A", ""),
    "HR": ("Croatia", "🇭🇷", "HALMED", "https://www.halmed.hr", "iF!", "A", "€80 excl. VAT"),
    "CY": ("Cyprus", "🇨🇾", "Pharmaceutical Services, Ministry of Health", "https://www.gov.cy/moh-phs/", "KEFEA", "A", "€75 excl. tax and gratuities"),
    "CZ": ("Czechia", "🇨🇿", "SÚKL", "https://sukl.gov.cz", "AIFP", "A", ""),
    "DK": ("Denmark", "🇩🇰", "Danish Medicines Agency (DKMA)", "https://laegemiddelstyrelsen.dk", "LIF", "F", "DKK 450 lunch / DKK 850 dinner, incl. VAT"),
    "EE": ("Estonia", "🇪🇪", "Ravimiamet", "https://www.ravimiamet.ee", "APME", "A", "€80 incl. VAT"),
    "FI": ("Finland", "🇫🇮", "Fimea", "https://fimea.fi", "PIF", "F", "€45 lunch / €100 dinner, incl. VAT"),
    "FR": ("France", "🇫🇷", "ANSM", "https://ansm.sante.fr", "LEEM", "F", "€70 incl. VAT"),
    "DE": ("Germany", "🇩🇪", "BfArM and Paul-Ehrlich-Institut", "https://www.bfarm.de", "vfa", "F", "€75 incl. VAT"),
    "GR": ("Greece", "🇬🇷", "EOF", "https://www.eof.gr", "SFEE", "F", ""),
    "HU": ("Hungary", "🇭🇺", "NNGYK", "https://nngyk.gov.hu", "AIPM", "A", "€110 excl. VAT"),
    "IS": ("Iceland", "🇮🇸", "Icelandic Medicines Agency", "https://www.ima.is", "Icelandic Association of the Pharmaceutical Industry", "A", "ISK 7,500 lunch / ISK 20,000 dinner"),
    "IE": ("Ireland", "🇮🇪", "HPRA", "https://www.hpra.ie", "IPHA", "F", "€90 incl. VAT, excl. gratuities"),
    "IT": ("Italy", "🇮🇹", "AIFA", "https://www.aifa.gov.it", "Farmindustria", "F", "€70 incl. VAT"),
    "LV": ("Latvia", "🇱🇻", "State Agency of Medicines (ZVA)", "https://www.zva.gov.lv", "AFA", "A", ""),
    "LT": ("Lithuania", "🇱🇹", "VVKT", "https://vvkt.lrv.lt", "IFPA", "A", ""),
    "LU": ("Luxembourg", "🇱🇺", "Health Directorate", "https://santesecu.public.lu", "IML", "A", ""),
    "MT": ("Malta", "🇲🇹", "Medicines Authority", "https://medicinesauthority.gov.mt", "PRIMA", "A", "€60 incl. VAT"),
    "NL": ("Netherlands", "🇳🇱", "CBG-MEB", "https://www.cbg-meb.nl", "Vereniging Innovatieve Geneesmiddelen", "F", "€75 incl. VAT"),
    "NO": ("Norway", "🇳🇴", "Norwegian Medical Products Agency (DMP)", "https://www.dmp.no", "LMI", "F", ""),
    "PL": ("Poland", "🇵🇱", "URPL and GIF", "https://www.urpl.gov.pl", "INFARMA", "F", "PLN 200 incl. VAT"),
    "PT": ("Portugal", "🇵🇹", "INFARMED", "https://www.infarmed.pt", "APIFARMA", "F", "€60 incl. VAT"),
    "RO": ("Romania", "🇷🇴", "ANMDMR", "https://www.anm.ro", "ARPIM", "A", ""),
    "SK": ("Slovakia", "🇸🇰", "ŠÚKL", "https://www.sukl.sk", "AIFP", "A", "€75 per meal, €150 per day, incl. VAT"),
    "SI": ("Slovenia", "🇸🇮", "JAZMP", "https://www.jazmp.si", "EIG", "A", "€80 incl. VAT"),
    "ES": ("Spain", "🇪🇸", "AEMPS", "https://www.aemps.gob.es", "Farmaindustria", "F", "€70 incl. VAT"),
    "SE": ("Sweden", "🇸🇪", "Läkemedelsverket", "https://www.lakemedelsverket.se", "LIF Sweden", "F", "SEK 350 lunch / SEK 950 dinner, incl. VAT"),
    "CH": ("Switzerland", "🇨🇭", "Swissmedic", "https://www.swissmedic.ch", "Interpharma", "F", "CHF 100 incl. VAT"),
    "UK": ("United Kingdom", "🇬🇧", "MHRA", "https://www.gov.uk/mhra", "ABPI", "F", ""),
}
COUNTRIES = {k: dict(zip(("name", "flag", "agency", "agency_url", "assoc", "status", "meal"), v)) for k, v in _C.items()}

# Reviewed pricing, reimbursement and national-law facts: code -> [(label, text, source key)]
ACCESS = {
    "CY": [
        ("Who sets prices", "The Ministry of Health's Pharmaceutical Services, advised by the Drug Price Control Committee.", "ppri-cy"),
        ("Pricing method", "New medicines are priced against other countries (external reference pricing) for outpatient and inpatient care. Prices can be revised every year.", "oecd-cy"),
        ("Generics", "Internal reference pricing covers interchangeable medicines with generic competition.", "oecd-cy"),
        ("Who reimburses", "The Health Insurance Organisation (HIO) under GeSY. Its Council decides after a recommendation from the advisory committee.", "obs-cy"),
        ("Not on the list", "Products that are not listed may be covered case by case.", "who-cy"),
        ("Core law", "Law 70(I)/2001 on quality control, supply and prices of medicines for human use.", "obs-cy"),
        ("Advertising", "Medicines advertising is governed by the same law, 70(I)/2001.", "law-cy"),
    ],
    "DE": [
        ("HTA", "IQWiG prepares the assessment reports. The Federal Joint Committee (G-BA) carries out the appraisal.", "ppri-de"),
        ("Pricing method", "No external reference pricing, according to the 2025 PPRI brief.", "ppri-de"),
        ("HTA use", "WHO Europe lists Germany among the countries that use HTA systematically.", "who-payer"),
    ],
    "BE": [
        ("Who sets prices", "The Minister of Economic Affairs sets the maximum ex-factory price.", "hl-2025"),
        ("Who reimburses", "The Minister of Social Affairs decides, on a proposal from the Commission for Reimbursement of Medicines (CRM).", "hl-2025"),
        ("Timelines", "Pricing within 90 days and reimbursement within 180 days, with shorter periods for some classes.", "hl-2025"),
        ("Core law", "Law of 14 July 1994 on compulsory health insurance and the Royal Decree of 1 February 2018.", "hl-2025"),
    ],
    "FR": [
        ("HTA", "HAS: the Transparency Committee assesses clinical value and the CEESP assesses economic value when required.", "hl-2025"),
        ("Who sets prices", "CEPS negotiates list and net prices with the company.", "hl-2025"),
        ("Who reimburses", "Ministers decide on listing. UNCAM sets the patient contribution rate.", "hl-2025"),
        ("Timelines", "180 days on paper. Average time to market was 527 days in 2022.", "hl-2025"),
    ],
    "SE": [("Pricing method", "PPRI's 2018 report describes Sweden as the only network country with a full value-based pricing system.", "ppri-2018"),
           ("HTA use", "WHO Europe lists Sweden among the countries that use HTA systematically.", "who-payer")],
}
for _k in ("DK", "HU", "LV", "LT", "MT", "NL", "NO", "PL", "PT", "UK"):
    ACCESS[_k] = [("HTA use", f"WHO Europe lists {'the ' if _k in ('NL', 'UK') else ''}{COUNTRIES[_k]['name']} among the countries that use HTA systematically in pricing and reimbursement.", "who-payer")]

# Reported Cyprus items that VigiEye has NOT confirmed on the official page. Shown only on the Cyprus
# page with that label; never copied into the updates table, the monitoring record or emails.
CYPRUS_WATCH = [
    ("2026-12-22", "HIO / GeSY", "Polycitra supply very limited", "Reported as reserved for a defined patient group, with a new prescription and a request from the doctor. New stock is expected in January 2027."),
    ("2026-12-21", "HIO / GeSY", "Orodispersible budesonide added to the reimbursed list", "Reported for eosinophilic oesophagitis, with reimbursement criteria."),
    ("2026-12-17", "HIO / GeSY", "Xeplion 150 mg out of stock", "A paliperidone replacement is reported as available to order."),
    ("2026-12-16", "HIO / GeSY", "Vabysmo and Eylea 8 mg move to CPT lists only", "Reported as effective 15 December 2026. Outpatient codes close on 6 February 2027."),
    ("2026-12-11", "Pharmaceutical Services", "Warning on botulism cases and illegal botulinum toxin", "Reported as following a notice from Greece's EOF on 10 December."),
    ("2026-12-08", "Pharmaceutical Services", "Melatonin above 1 mg classified as a medicine", "Drug Council decision of 25 November 2026. A marketing authorisation is needed, with a reported six months to use up supplement stock."),
]

LEGISLATION = [
    ("3 December 2026", "done", "Published", "Regulation (EU) 2026/2648 and Directive (EU) 2026/2649 appear in the Official Journal.", "ema-npl"),
    ("23 December 2026", "done", "In force", "Both acts enter into force.", "ema-npl"),
    ("June 2027", "next", "Shortage rules apply", "The Regulation's articles on shortage notifications, prevention plans and monitoring start to apply, six months after entry into force.", "crowell-npl"),
    ("December 2027", "later", "Optional supply obligation", "Member States may apply the Directive's Article 59 supply obligation to products authorised after entry into force.", "crowell-npl"),
    ("December 2028", "later", "General application", "The Regulation applies in general, and national laws must have transposed the Directive.", "ema-npl"),
]
PACKAGE_CHANGES = [
    ("Applies already", "Some chapters of the Regulation applied from entry into force, including critical medicines, regulatory sandboxes and antimicrobial vouchers.", "crowell-npl"),
    ("Regulatory protection", "Eight years of data protection stay. Baseline market protection falls from two years to one, with conditions that can extend the total.", "crowell-npl"),
    ("Orphan medicines", "Orphan exclusivity falls to nine years.", "crowell-npl"),
    ("Applications in progress", "Applications submitted before the general application date keep the current data protection rules.", "crowell-npl"),
    ("Antimicrobials", "A transferable voucher gives one extra year of data protection, with a cap on the sales of the product it is used for.", "crowell-npl"),
]
HTA_TIMELINE = [
    ("12 January 2025", "done", "Oncology and ATMPs", "Joint clinical assessment starts under Regulation (EU) 2021/2282.", "ec-hta"),
    ("13 January 2028", "next", "Orphan medicines", "Medicines with an orphan designation come into scope.", "cup-hta"),
    ("13 January 2030", "later", "All centrally assessed medicines", "Scope extends to all medicines with an EMA marketing authorisation application.", "cup-hta"),
]
EFPIA_CODE = [
    ("Gifts", "Art. 11", "Gifts for personal benefit, cash and personal services are prohibited.", "Block gift items in purchasing"),
    ("Meals", "Art. 10.05", "Only within the limit in the national code. The host country's limit applies.", "Check the host country's limit before booking"),
    ("Events and hospitality", "Art. 10, 13", "Suitable venue; travel, meals, accommodation and genuine registration fees only. No entertainment.", "Keep agenda, venue rationale and attendee list"),
    ("Donations and grants", "Art. 12", "To organisations only, for healthcare, research or education, with records and no inducement.", "Written request, review and agreement on file"),
    ("Contracted services", "Art. 15", "Written contract before work starts, a documented need and fair market value.", "Needs assessment and FMV record for each contract"),
    ("Samples", "Art. 19", "Exceptional: up to 4 per product per professional per year, for 2 years after the first request.", "Signed, dated requests and a sample log"),
    ("Staff and approval", "Art. 20", "A scientific service with a doctor or pharmacist approves promotional material. Staff know the applicable codes.", "Named approver and training records"),
    ("Patient organisations", "Art. 14, 21", "Independence is respected. Significant support needs a written agreement with amount and purpose.", "Signed agreement for each project"),
    ("Disclosure", "Art. 22–24", "Yearly, within 6 months of the period's end (window 20–30 June). Public for at least 3 years, records kept for at least 5.", "Data freeze, methodology note, publish by 30 June"),
    ("Enforcement", "Art. 25, 28", "National associations enforce the code. Sanctions must be proportionate.", "Know the national complaint route"),
]
