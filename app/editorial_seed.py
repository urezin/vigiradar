"""Signed-off house columns shipped with the code (the daily generator adds its own to the database)."""
from __future__ import annotations

_D = "2026-12-30"
_M = "claude-opus-5-6"


def _s(title, url, pub, d=_D):
    return {"title": title, "url": url, "publisher": pub, "date": d}


_NPL = _s("EMA welcomes publication of new EU pharmaceutical legislation",
          "https://www.ema.europa.eu/en/news/ema-welcomes-publication-new-eu-pharmaceutical-legislation", "EMA", "2026-12-03")
_HTA = _s("Implementation of the Regulation on health technology assessment",
          "https://health.ec.europa.eu/health-technology-assessment/implementation-regulation-health-technology-assessment_en", "European Commission")
_CODE = _s("EFPIA Code of Practice, consolidated version 2026", "https://www.efpia.eu/media/uzqpperi/efpia-code-of-practice-2026.pdf", "EFPIA")
_MEAL = _s("Meals and drinks scorecard", "https://www.efpia.eu/media/fb1ecnxc/scorecard_meals_and_drinks_20261118.pdf", "EFPIA", "2026-11-18")
_CYO = _s("Cyprus: regulation of services and goods",
          "https://eurohealthobservatory.who.int/monitors/health-systems-monitor/countries-hspm/hspm/cyprus2025/organization-and-governance/regulation",
          "European Observatory on Health Systems and Policies")
_CYW = _s("Cyprus: health system summary 2026", "https://iris.who.int/server/api/core/bitstreams/a2d08b08-91a2-447e-a023-b81fff85b6fa/content", "WHO")


def _a(slug, section, title, dek, sections, take, sources):
    return {"slug": f"{_D}-view-{slug}", "type": "opinion", "section": section, "title": title, "dek": dek, "date": _D,
            "sections": [{"heading": h, "paragraphs": p} for h, p in sections], "takeaways": take, "model": _M, "sources": sources}


SEED = [
    _a("eu-pharma-law-first-deadline-is-2027", "regulatory",
       "EU pharma law: the first real deadline is 2027, not 2028",
       "Most plans for the new EU package are built around December 2028. The shortage rules arrive about 18 months sooner.",
       [("Two dates, one of them overlooked",
         ["The new EU pharmaceutical Regulation and Directive entered into force on 23 December 2026. Most of the attention has gone to December 2028, when the package applies in general.",
          "That is the wrong date to plan around first. The Regulation's shortage chapter, which covers notifications, prevention plans and monitoring, starts to apply six months after entry into force. That means June 2027."]),
        ("Why shortages come first",
         ["A shortage prevention plan cannot be written by regulatory affairs alone. It needs supply, quality and commercial data that often sit in different systems and different countries.",
          "Companies that begin in spring will find that the hard part is not the template. It is agreeing who owns the forecast and who presses the button when supply is at risk."]),
        ("The case for waiting",
         ["There is a fair argument for patience. Guidance is still to come, and early templates may have to be redone.",
          "But the data work does not depend on the template. Mapping products, sites, alternative suppliers and local contacts will be useful whatever the final form looks like."]),
        ("Our view",
         ["Treat 2027 as the first phase and 2028 as the second. A company that is ready for shortages will already have the governance it needs for the rest."])],
       ["Name one owner for shortage notifications in each country", "List the products with a single source of supply", "Put June 2027 in the regulatory calendar now"], [_NPL]),
    _a("orphan-teams-should-start-hta-work-now", "market-access",
       "Orphan teams should start their joint HTA work now",
       "Orphan medicines join EU joint clinical assessment in January 2028. For products in development today, the evidence is already being decided.",
       [("The date looks distant and is not",
         ["Joint clinical assessment has applied to oncology products and advanced therapies since January 2025. Medicines with an orphan designation follow in January 2028.",
          "A product that will be filed in 2028 has a pivotal trial running, or about to start. Its comparator, endpoints and subgroups are being fixed now."]),
        ("What makes orphan products different",
         ["Small populations, single-arm trials and scarce natural-history data are normal in rare disease. They are also what assessors find hardest to work with.",
          "Registries can close part of that gap, but only when they are designed with assessment in mind and started years before filing."]),
        ("The counter-argument",
         ["Pricing and reimbursement stay national, so some teams see joint assessment as an extra dossier on top of the old ones. That concern is reasonable.",
          "It is also a reason to prepare. A weak joint report will be read by every national payer at once."]),
        ("Our view",
         ["Market access should have a seat when the trial is designed, not when the label is known. For orphan products that moment is this year."])],
       ["Check which pipeline products could be filed from January 2028", "Review comparators and endpoints with market access in the room", "Decide early whether a registry is needed"], [_HTA]),
    _a("one-efpia-code-many-national-limits", "quality",
       "One EFPIA Code, many national limits: where compliance slips",
       "The European code is common ground. The mistakes happen in the national detail, starting with something as simple as dinner.",
       [("The rule everyone knows",
         ["Companies must keep hospitality modest, contract before work begins and publish transfers of value once a year. Few compliance teams would struggle to recite that.",
          "The difficulty is that the EFPIA Code hands important details to national codes, and for hospitality the host country's limit applies."]),
        ("A small example with large consequences",
         ["EFPIA's November 2026 scorecard shows how far limits vary. France and Spain list 70 euros including VAT, Hungary lists 110 euros excluding VAT, and Cyprus lists 75 euros excluding tax and gratuities.",
          "A regional team that applies one figure everywhere will be wrong somewhere. The tax basis matters as much as the number."]),
        ("Is this only about meals?",
         ["Some will say that a few euros are not a serious compliance risk. Taken alone, that is true.",
          "But a missed limit is easy for an auditor to find, and it raises a harder question: if the company did not check this, what else did it not check?"]),
        ("Our view",
         ["National rules belong in the approval step, not in a policy document. The person booking an event should see the host country's limit before they can submit the request."])],
       ["Store limits by country with their tax basis and review date", "Check the host country, not the company's home country", "Start the disclosure data freeze well before the June window"], [_CODE, _MEAL]),
    _a("cyprus-belongs-in-your-monitoring-scope", "market-access",
       "Cyprus is small. It still belongs in your monitoring scope",
       "Two bodies, a national language and few machine-readable notices make Cyprus easy to miss. That is why it needs a named owner.",
       [("A market with two doors",
         ["In Cyprus, authorisation and pricing sit with the Pharmaceutical Services of the Ministry of Health. Reimbursement sits with the Health Insurance Organisation, which runs the General Healthcare System, GeSY.",
          "A company that watches only one of them sees half of the picture. A price can be in place while the reimbursement decision is still open."]),
        ("The monitoring gap",
         ["Many surveillance tools rely on feeds. VigiEye has found no usable public feed for the Cyprus authorities, and automated reading of their pages is restricted.",
          "Our own coverage had this gap too. We now show Cyprus on its own page, and label any item we have not confirmed on the official site."]),
        ("Is it worth the effort?",
         ["The sales case is modest, and nobody should pretend otherwise. But the obligations of a marketing authorisation holder do not shrink with the size of the population.",
          "Many companies also run Cyprus from Athens. The two systems are different, and habits from Greece do not transfer automatically."]),
        ("Our view",
         ["Give Cyprus a named owner and a documented weekly manual check of both bodies. A dated note saying that nothing was found is better evidence than silence."])],
       ["Name one person for Cyprus monitoring", "Check the Ministry and the HIO separately", "Record the check even when there is nothing new"], [_CYO, _CYW]),
]
BY_SLUG = {a["slug"]: a for a in SEED}
