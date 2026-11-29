import httpx
import respx

from app.config import Settings
from app.enrich import contact_pages, find_contacts, pick_generic_email, pick_phone
from app.sources.http import PoliteClient

HOME = """<html><a href="/kontakt-oss">Kontakt oss</a> <a href="tel:+47 22 33 44 55">Ring</a>
<p>ola.nordmann@firma.no</p> <img src="logo@2x.png"> support@wixpress.com</html>"""
CONTACT = "<p>Skriv til post@firma.no eller jobb@firma.no. Daglig leder: kari.hansen@firma.no</p>"


def test_generic_only_and_prefers_jobs():
    assert pick_generic_email(CONTACT, "firma.no") == "jobb@firma.no"
    assert pick_generic_email(HOME, "firma.no") is None  # imienny adres i obce domeny pomijane
    assert pick_generic_email("info@innafirma.no", "firma.no") is None


def test_phone_and_contact_links():
    assert pick_phone(HOME) == "+4722334455"
    assert contact_pages(HOME, "https://www.firma.no/") == ["https://www.firma.no/kontakt-oss"]


@respx.mock
def test_find_contacts_follows_contact_page():
    respx.get("https://www.firma.no/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.firma.no/").mock(return_value=httpx.Response(200, text=HOME))
    respx.get("https://www.firma.no/kontakt-oss").mock(return_value=httpx.Response(200, text=CONTACT))
    res = find_contacts(PoliteClient(Settings.from_env(), delay_s=0), "https://www.firma.no/")
    assert res == {"email": "jobb@firma.no", "phone": "+4722334455", "source": "https://www.firma.no/kontakt-oss"}


@respx.mock
def test_robots_respected():
    respx.get("https://blokada.no/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nDisallow: /"))
    assert find_contacts(PoliteClient(Settings.from_env(), delay_s=0), "https://blokada.no")["error"] == "robots"
