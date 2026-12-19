from app.sources.successfactors import SuccessFactorsSource, location, page_title


class _Resp:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeHttp:
    def __init__(self, pages: dict[str, str]) -> None:
        self.pages = pages

    def get(self, url: str) -> _Resp:
        return _Resp(self.pages[url])


def _page(title: str, address: str, extra: str = "") -> str:
    return (
        f'<html><head><meta property="og:title" content="{title}" /><title>{title} Stellendetails | SV</title>'
        f"<script>var x = 'Stellenbeschreibung';</script></head><body><nav>Karriere</nav>"
        f"<span>Stellenbeschreibung</span><h1>{title}</h1><span>Adresse: </span><span>{address}</span>"
        f"<p>Das bewegst du</p><ul><li>Abwaschen</li></ul>{extra}"
        "<p>Das bieten wir dir</p><p>Kostenlose Verpflegung, CHF 500 Bonus</p>"
        "<p>Patrick, HR Assistant</p></body></html>"
    )


def test_page_title_strips_suffix():
    assert page_title("<title>Verkäufer:in Food Stellendetails | Coop</title>") == "Verkäufer:in Food"
    assert page_title("<title>Barista (h/f/x) 100% Détails du poste | SV Group</title>") == "Barista (h/f/x) 100%"


def test_location_from_address_line_and_url():
    assert location("Adresse: \nThurgauerstrasse 130, 8152 Opfikon\nText", "https://x/job/a/1/") == ("CH", "Opfikon")
    assert location("Adresse: Hauptstr. 1, 85221 Dachau", "https://x/job/a/1/") == ("DE", "Dachau")
    u = "https://jobs.tertianum.ch/job/Schlieren-Mitarbeiterin-Hauswirtschaft-Z%C3%BCri-8952/1465142633/"
    assert location("bez adresu", u) == ("CH", "Schlieren")
    assert location("bez adresu", "https://x/job/Koch-90/1462823833/") == (None, None)


def test_fetch_keeps_swiss_jobs_and_cuts_benefits():
    base = "https://jobs.sv-group.com"
    ok, de = f"{base}/job/Abw%C3%A4scher-20-40/1464256933/", f"{base}/job/Dachau-K%C3%BCchenhilfe-BY/1461020033/"
    http = _FakeHttp({
        f"{base}/sitemap.xml": f"<urlset><url><loc>{base}/job/Abw%C3%A4scher-20-40/1464256933/</loc></url>"
                               f"<url><loc>{base}/job/Dachau-K%C3%BCchenhilfe-BY/1461020033/</loc></url>"
                               f"<url><loc>{base}/content/ueber-uns/</loc></url></urlset>",
        ok: _page("Abwäscher (d/w/m) 20-40%", "Worbstrasse 1, 3073 Gümligen"),
        de: _page("Küchenhilfe (d/w/m)", "Am Kalterbach 9, 85221 Dachau"),
    })  # fmt: skip
    s = SuccessFactorsSource("sf_sv", {"company": "sv-group", "employer": "SV Group", "sitemap": f"{base}/sitemap.xml",
                                       "country": "CH", "countries": ["CH"], "body_start": ["Stellenbeschreibung"],
                                       "body_end": ["Das bieten wir dir"]}, client=http)  # fmt: skip
    raws = s.fetch()
    assert [r.external_id for r in raws] == ["1464256933"]
    j = s.normalize(raws[0])
    assert j.title == "Abwäscher (d/w/m) 20-40%" and j.country == "CH" and j.city == "Gümligen"
    assert j.employer_name == "SV Group"
    assert "Abwaschen" in j.description and "Bonus" not in j.description and "Patrick" not in j.description
    assert "Karriere" not in j.description and j.salary_min is None
