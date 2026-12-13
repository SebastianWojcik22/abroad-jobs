from app.careers import career_links, domain, page_facts


def test_domain():
    assert domain("https://www.Hotel-Alpina.ch/de/") == "hotel-alpina.ch"
    assert domain("hotel.ch") == "hotel.ch"


def test_career_links_by_text_and_href_skip_shop():
    html = """
    <a href="/de/gutschein">Jobs Gutschein</a>
    <a href="/de/ueber-uns/offene-stellen"><span>Offene Stellen</span></a>
    <a href="https://karriere.sunstar.ch/">Karriere</a>
    <a href="/menu.pdf">Jobs</a>
    """
    links = career_links(html, "https://hotel.ch/")
    assert links[0] == "https://hotel.ch/de/ueber-uns/offene-stellen"
    assert "https://karriere.sunstar.ch/" in links
    assert not any("gutschein" in u or u.endswith(".pdf") for u in links)


def test_page_facts():
    html = (
        '<script type="application/ld+json">{"@type": "JobPosting"}</script>'
        '<a href="https://boards.greenhouse.io/x">x</a><p>Wir suchen Koch und Servicemitarbeiterin</p>'
    )
    f = page_facts(html)
    assert f["jsonld"] and f["ats"] == ["greenhouse"] and f["roles"] == 2
