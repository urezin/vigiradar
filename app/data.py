"""Countries and subjects used by the workspace filters. (The invented sample updates were removed on
30 Dec 2026: a monitoring tool must show an outage as an outage.)"""

COUNTRIES = {
    "EU": "European Union (EMA / EUR-Lex)",
    "DE": "Germany (BfArM / PEI)",
    "FR": "France (ANSM)",
    "ES": "Spain (AEMPS)",
    "IT": "Italy (AIFA)",
    "NL": "Netherlands (CBG-MEB)",
    "IE": "Ireland (HPRA)", "CY": "Cyprus (Pharmaceutical Services)",
    "SE": "Sweden (Läkemedelsverket)",
    "US": "United States (FDA)",
    "UK": "United Kingdom (MHRA)",
    "INT": "International (WHO)",
    "AT": "Austria (BASG)", "BE": "Belgium (FAMHP)", "BG": "Bulgaria (BDA)", "CZ": "Czechia (SÚKL)",
    "DK": "Denmark (DKMA)", "EE": "Estonia (Ravimiamet)", "FI": "Finland (Fimea)", "GR": "Greece (EOF)",
    "HU": "Hungary (NNGYK)", "PT": "Portugal (INFARMED)", "SK": "Slovakia (ŠÚKL)", "SI": "Slovenia (JAZMP)",
    "PL": "Poland (URPL / GIF)", "RO": "Romania (ANMDMR)", "CA": "Canada (Health Canada)", "MT": "Malta (Medicines Authority)", "LU": "Luxembourg (Health Directorate)",
}

SUBJECTS = [
    "Signal management", "PSUR / PBRER", "Labelling & SmPC", "GVP modules",
    "Clinical trials (CTR)", "Falsified medicines", "RMP & PASS",
    "Shortages & recalls", "Fees & guidance", "Market access", "Compliance & enforcement",
]
