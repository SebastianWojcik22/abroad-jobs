"""CLI: python -m app <komenda>. Każdy krok pipeline'u da się wywołać ręcznie, z cron i z n8n."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from app.config import Settings, load_dotenv
from app.llm import MODEL
from app.localize import LANGS as CONTENT_LANGS
from app.sources import registry

log = logging.getLogger("app")


def cmd_fx(args: argparse.Namespace, settings: Settings) -> int:
    from app.fx.nbp import fetch_table_a

    fx = fetch_table_a()
    log.info("NBP %s z %s: %d walut", fx.table_no, fx.rate_date, len(fx.to_pln))
    if args.dry_run or not settings.database_url:
        if not settings.database_url:
            log.warning("Brak DATABASE_URL – tylko wypisuję kursy.")
        print(json.dumps({k: str(v) for k, v in fx.to_pln.items()}, indent=2))
        return 0
    from app.db import connect, save_fx_table

    with connect(settings) as conn:
        n = save_fx_table(conn, fx)
    log.info("Zapisano %d kursów", n)
    return 0


def cmd_sources(args: argparse.Namespace, settings: Settings) -> int:
    print("\n".join(registry.adapter_kinds()) or "(brak zarejestrowanych adapterów)")
    return 0


def cmd_ingest(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.pipeline import run_ingest
    from app.scoring import score_jobs

    with connect(settings) as conn:
        res = run_ingest(conn, [args.source] if args.source else None, trigger=args.trigger)
        scored = score_jobs(conn)
    log.info("Oceniono %d ofert", scored)
    print(json.dumps({"run_id": res.run_id, "status": res.status,
                      "sources": [s.__dict__ for s in res.sources]}, ensure_ascii=False, indent=2))  # fmt: skip
    return 0 if res.status != "failed" else 1


def cmd_score(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.scoring import score_jobs

    with connect(settings) as conn:
        n = score_jobs(conn, brand_slug=args.brand)
    log.info("Oceniono %d ofert", n)
    return 0


def cmd_audit(args: argparse.Namespace, settings: Settings) -> int:
    from app.audit import audit_jobs
    from app.db import connect

    with connect(settings) as conn:
        report = audit_jobs(conn, limit_examples=args.examples)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


def cmd_review(args: argparse.Namespace, settings: Settings) -> int:
    from app.audit import suspect_none
    from app.db import connect
    from app.review import review_jobs
    from app.scoring import score_jobs

    with connect(settings) as conn:
        if not args.dry_run:
            # klasyfikacja (sekcja, poziom, branża) z najnowszego polskiego opisu i grupy zawodu: kroki translate,
            # occupation i localize idą po ingest, więc bez tego kontrola publikowała oferty z wczorajszą
            # klasyfikacją (skan 19.12.2026: kierownik i dyrektor w „Bez doświadczenia”)
            log.info("Przeliczono klasyfikację %d ofert przed kontrolą", score_jobs(conn))
        res = review_jobs(conn, apply=not args.dry_run)
        # stały test sensu etykiety „Bez doświadczenia” (bez AI): po przeliczeniu powinno być 0 podejrzanych
        suspects = suspect_none(conn)
    if suspects["suspects"]:
        log.warning(
            "Podejrzane „Bez doświadczenia”: %d (w tym na stronie: %d)",
            suspects["suspects"],
            suspects["suspects_approved"],
        )
    print(json.dumps({"dry_run": args.dry_run, **res.stats(), "demoted_examples": res.items[:40],
                      "suspect_none": suspects}, ensure_ascii=False, indent=1))  # fmt: skip
    return 0


def _claude(settings: Settings, dry_run: bool, what: str, batch: bool = False):
    """Klient Claude albo None (próba albo brak klucza – wtedy polecenie tylko liczy).

    Zawsze z licznikiem tokenów (strażnik budżetu, D23); `batch=True` – zapytania przez Batch API (−50%).
    """
    if dry_run:
        return None
    if not settings.anthropic_api_key:
        log.warning("Brak ANTHROPIC_API_KEY – tylko liczę %s", what)
        return None
    import anthropic

    from app.llm import Client

    return Client(anthropic.Anthropic(api_key=settings.anthropic_api_key), batch=batch)


def _budgeted(conn, settings: Settings, args: argparse.Namespace, what: str):
    """(klient, budżet) dla płatnego kroku: Batch według ai_budget.use_batch, budżet z bazy."""
    from app import budget as bud

    b = bud.load(conn)
    batch = b.use_batch and not getattr(args, "no_batch", False)
    return _claude(settings, args.dry_run, what, batch=batch), b


def cmd_translate(args: argparse.Namespace, settings: Settings) -> int:
    from app import budget as bud
    from app.db import connect
    from app.translate import translate_titles

    with connect(settings) as conn:
        client, b = _budgeted(conn, settings, args, "oferty bez polskiego tytułu")
        limit = bud.allow(conn, b, "translate", args.limit) if client else args.limit
        res = translate_titles(conn, client, limit=limit, apply=not args.dry_run)
        if client:
            bud.record(conn, b, "translate", client, res.translated + res.failed, MODEL)
    print(json.dumps({"dry_run": args.dry_run or client is None, **res.stats(),
                      "waiting_titles": res.items if args.list else res.items[:20]},
                     ensure_ascii=False, indent=1))  # fmt: skip
    return 0


def cmd_localize(args: argparse.Namespace, settings: Settings) -> int:
    from app import budget as bud
    from app.db import connect
    from app.localize import localize_jobs, recheck_jobs

    with connect(settings) as conn:
        client, b = _budgeted(conn, settings, args, "oferty bez opisu w języku strony")
        limit, recheck = args.limit, args.recheck
        if client:  # nowe opisy mają pierwszeństwo przed ponowną kontrolą starych
            n = bud.allow(conn, b, "localize", args.limit + args.recheck)
            limit, recheck = min(args.limit, n), max(0, min(args.recheck, n - args.limit))
        res = localize_jobs(conn, client, limit=limit, apply=not args.dry_run, lang=args.lang, country=args.country)
        rc = recheck_jobs(conn, client, limit=recheck, apply=not args.dry_run, lang=args.lang)
        if client:
            bud.record(conn, b, "localize", client, res.passed + res.failed + rc.still_ok + rc.failed, MODEL)
    print(json.dumps({"dry_run": args.dry_run or client is None, "lang": args.lang, **res.stats(),
                      "examples": res.items, "recheck": {**rc.stats(), "examples": rc.items}},
                     ensure_ascii=False, indent=1))  # fmt: skip
    return 0


def cmd_occupation(args: argparse.Namespace, settings: Settings) -> int:
    from app import budget as bud
    from app.db import connect
    from app.occupation import classify_jobs

    with connect(settings) as conn:
        client, b = _budgeted(conn, settings, args, "oferty bez stawki do przypisania grupy zawodu")
        limit = bud.allow(conn, b, "occupation", args.limit) if client else args.limit
        res = classify_jobs(conn, client, limit=limit, apply=not args.dry_run, country=args.country)
        if client:
            bud.record(conn, b, "occupation", client, res.candidates, MODEL)
    print(json.dumps({"dry_run": args.dry_run or client is None, **res.stats(), "disagreed_examples": res.items},
                     ensure_ascii=False, indent=1))  # fmt: skip
    return 0


def cmd_verify(args: argparse.Namespace, settings: Settings) -> int:
    """AI-sędzia (D23): ocena nowych prostych ofert raz na ofertę + raport głosowania 2 z 3 (bez zmian etykiet)."""
    from app import budget as bud
    from app.db import connect
    from app.exp_verify import judge_jobs, vote_report

    with connect(settings) as conn:
        client, b = _budgeted(conn, settings, args, "proste oferty do oceny AI-sędziego")
        limit = bud.allow(conn, b, "judge", args.limit) if client else 0
        res = judge_jobs(conn, client, limit)
        if client:
            bud.record(conn, b, "judge", client, int(res.get("judged", 0)), MODEL)
        report = vote_report(conn, examples=args.examples)
    print(json.dumps({"dry_run": client is None, **res, "votes": report}, ensure_ascii=False, indent=1))
    return 0


def cmd_exp_audit(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.exp_audit import run

    client = _claude(settings, args.dry_run, "oferty do próby AI")
    with connect(settings) as conn:
        res = run(conn, client, n=args.n, max_input_tokens=args.max_input_tokens, dry_run=args.dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def cmd_judge(args: argparse.Namespace, settings: Settings) -> int:
    import os

    from app.db import connect
    from app.judge import AnthropicJudge, OpenAICompatJudge, run

    if args.provider == "anthropic":
        client = _claude(settings, args.dry_run, "oferty do testu modeli")
        if client is None and not args.dry_run:
            return 1
        judge = AnthropicJudge(client)
    else:
        base = args.base_url or os.getenv("JUDGE_BASE_URL") or "http://localhost:11434/v1"
        model = args.model or os.getenv("JUDGE_MODEL")
        if not model:
            log.error("Podaj --model albo JUDGE_MODEL (np. gemma4:27b)")
            return 2
        judge = OpenAICompatJudge(base, model, os.getenv("JUDGE_API_KEY"), think=not args.no_think)
    if args.input:
        from app.judge import run_file

        tag = "_nothink" if args.no_think else ""
        out = args.output or f"verdicts_{judge.model.replace(':', '_').replace('/', '_')}{tag}.jsonl"
        print(json.dumps(run_file(judge, args.input, out, limit=args.limit), ensure_ascii=False, indent=1))
        return 0
    with connect(settings) as conn:
        res = run(conn, judge, limit=args.limit, max_input_tokens=args.max_input_tokens,
                  redo=args.redo, dry_run=args.dry_run)  # fmt: skip
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def cmd_judge_export(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.judge import export_all, export_test_set

    with connect(settings) as conn:
        n = export_all(conn, args.output, args.scope) if args.scope else export_test_set(conn, args.output)
    print(json.dumps({"exported": n, "file": args.output}))
    return 0


def cmd_judge_compare(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.judge import compare

    with connect(settings) as conn:
        res = compare(conn, args.a, args.b)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def cmd_tr_export(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.tr_test import export

    with connect(settings) as conn:
        n = export(conn, args.output, n=args.n)
    print(json.dumps({"exported": n, "file": args.output}))
    return 0


def cmd_tr_run(args: argparse.Namespace, settings: Settings) -> int:
    import os

    from app.tr_test import OpenAICompatMessages, run

    base = args.base_url or os.getenv("JUDGE_BASE_URL") or "http://localhost:11434/v1"
    model = args.model or os.getenv("JUDGE_MODEL")
    if not model:
        log.error("Podaj --model albo JUDGE_MODEL (np. qwen3.8:27b-q4_K_M)")
        return 2
    client = OpenAICompatMessages(base, model, os.getenv("JUDGE_API_KEY"), think=not args.no_think)
    tag = "_nothink" if args.no_think else ""
    out = args.output or f"tr_{model.replace(':', '_').replace('/', '_')}{tag}.jsonl"
    print(json.dumps(run(client, args.input, out), ensure_ascii=False, indent=1))
    return 0


def cmd_tr_compare(args: argparse.Namespace, settings: Settings) -> int:
    from app.tr_test import compare

    n = compare(args.input, args.output, args.md)
    print(json.dumps({"offers": n, "file": args.md}))
    return 0


def cmd_spotcheck(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.sources.http import PoliteClient
    from app.spotcheck import spot_check

    client = PoliteClient(settings, delay_s=1.0)
    try:
        with connect(settings) as conn:
            res = spot_check(conn, client, n=args.n, apply=not args.dry_run)
    finally:
        client.close()
    print(json.dumps({"dry_run": args.dry_run, **res.stats(), "problems": res.items}, ensure_ascii=False, indent=1))
    return 0


def cmd_osm(args: argparse.Namespace, settings: Settings) -> int:
    from app.osm import fetch_osm, save_employers

    total = 0
    for country in args.country:
        rows = fetch_osm(country, restaurants=not args.no_restaurants, user_agent=settings.user_agent)
        with_email = sum(bool(r["contact_email"]) for r in rows)
        log.info(
            "OSM %s: %d firm (e-mail: %d, www: %d)",
            country,
            len(rows),
            with_email,
            sum(bool(r["website_url"]) for r in rows),
        )
        if args.dry_run or not settings.database_url:
            print(json.dumps(rows[:20], ensure_ascii=False, indent=2))
            continue
        from app.db import connect

        with connect(settings) as conn, conn.cursor() as cur:
            cur.execute("select id from public.sources where slug = 'osm_employers'")
            src = cur.fetchone()
            total += save_employers(conn, str(src[0]) if src else None, rows)
    log.info("Zapisano %d pracodawców z OSM", total)
    return 0


def cmd_enrich(args: argparse.Namespace, settings: Settings) -> int:
    from app.db import connect
    from app.enrich import enrich_employers

    with connect(settings) as conn:
        stats = enrich_employers(conn, settings, limit=args.limit)
    log.info("Kontakty pracodawców: %s", stats)
    return 0


def cmd_careers(args: argparse.Namespace, settings: Settings) -> int:
    from app.careers import scan_careers
    from app.db import connect

    with connect(settings) as conn:
        stats = scan_careers(conn, settings, limit=args.limit, country=args.country, workers=args.workers)
    print(json.dumps(stats, ensure_ascii=False))
    return 0


def cmd_ats_discover(args: argparse.Namespace, settings: Settings) -> int:
    from app.ats_discover import discover, promote
    from app.db import connect

    with connect(settings) as conn:
        found = discover(conn, settings, limit=args.limit, workers=args.workers)
        for f in found:
            print(json.dumps({**f, "countries": sorted(f["countries"]), "titles": f["titles"][:3]}, ensure_ascii=False))
        if args.apply:
            log.info("Dodano źródeł: %d", promote(conn, found))
    return 0


def cmd_adzuna_probe(args: argparse.Namespace, settings: Settings) -> int:
    from app.adzuna_probe import probe
    from app.sources.base import SourceNotConfigured

    try:
        rows = probe(settings)
    except SourceNotConfigured as e:
        log.warning("%s", e)
        return 0
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 0


def cmd_kraz(args: argparse.Namespace, settings: Settings) -> int:
    from app.agencies.kraz import fetch_abroad_agencies, save_agencies
    from app.sources.base import SourceNotConfigured

    try:
        records = fetch_abroad_agencies(settings)
    except SourceNotConfigured as e:
        log.warning("%s", e)
        return 0  # brak klucza to nie awaria – stub czeka na dostęp
    log.info("KRAZ: pobrano %d agencji kierujących za granicę", len(records))
    if args.dry_run or not settings.database_url:
        print(json.dumps(records[:3], ensure_ascii=False, indent=2))
        return 0
    from app.db import connect

    with connect(settings) as conn:
        created, updated = save_agencies(conn, records)
    log.info("KRAZ: nowe %d, zaktualizowane %d", created, updated)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app", description="Silnik abroad-jobs")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("fx", help="Pobierz kursy NBP (tabela A) i zapisz do fx_rates")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_fx)

    p = sub.add_parser("sources", help="Lista dostępnych adapterów źródeł")
    p.set_defaults(func=cmd_sources)

    p = sub.add_parser("ingest", help="Pobierz oferty z włączonych źródeł")
    p.add_argument("--source", help="slug źródła, np. ab_job_service_nl; domyślnie wszystkie włączone")
    p.add_argument("--trigger", choices=["manual", "cron", "webhook"], default="manual")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("score", help="Przelicz pay_score i quality_score (progi marki, najnowsze kursy)")
    p.add_argument("--brand", default="pl")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("audit", help="Audyt klasyfikacji aktywnych ofert (bez zapisu): różnice i twarde wymagania")
    p.add_argument("--examples", type=int, default=40)
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("review", help="Kontrola ofert: zatwierdza tylko te ze stawką z ogłoszenia, cofa wadliwe")
    p.add_argument("--dry-run", action="store_true", help="tylko policz, nic nie zapisuj")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("translate", help="Polskie tytuły ofert z obcych źródeł (Claude); bez klucza tylko liczy")
    p.add_argument("--limit", type=int, default=400)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--list", action="store_true", help="wypisz wszystkie czekające tytuły (id, tytuł)")
    p.set_defaults(func=cmd_translate)

    p = sub.add_parser("localize", help="Opis oferty w języku strony + kontrola przed publikacją (Claude)")
    p.add_argument("--limit", type=int, default=300)
    p.add_argument("--lang", default="pl", choices=sorted(CONTENT_LANGS), help="język strony")
    p.add_argument("--recheck", type=int, default=0, help="ile opisów ze strony sprawdzić ponownie")
    p.add_argument("--country", help="tylko oferty z tego kraju (kod, np. CH)")
    p.add_argument("--dry-run", action="store_true", help="tylko policz oferty czekające na opis")
    p.set_defaults(func=cmd_localize)

    p = sub.add_parser("verify", help="AI-sędzia doświadczenia (D23): Haiku raz na prostą ofertę + raport 2 z 3")
    p.add_argument("--limit", type=int, default=2000)
    p.add_argument("--examples", type=int, default=40)
    p.add_argument("--dry-run", action="store_true", help="bez AI: tylko raport głosowania")
    p.add_argument("--no-batch", action="store_true", help="zwykłe API zamiast Batch")
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("occupation", help="Grupa zawodu ofert bez stawki (szacunek płac), podwójna klasyfikacja")
    p.add_argument("--limit", type=int, default=500)
    p.add_argument("--country", help="tylko oferty z tego kraju (kod, np. CH)")
    p.add_argument("--dry-run", action="store_true", help="tylko policz oferty do klasyfikacji")
    p.set_defaults(func=cmd_occupation)

    p = sub.add_parser("exp-audit", help="Próba AI: ocena doświadczenia na losowej próbce ofert (raport, bez zapisu)")
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--max-input-tokens", type=int, default=600_000, help="twardy limit kosztu (tokeny wejścia)")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_exp_audit)

    p = sub.add_parser("judge", help="Test modeli: ocena ofert ze strony wybranym modelem (model_verdicts)")
    p.add_argument(
        "--provider",
        choices=["anthropic", "openai"],
        default="openai",
        help="anthropic = Claude Haiku; openai = API zgodne z OpenAI (Ollama lokalnie, DeepSeek, Mistral…)",
    )
    p.add_argument("--model", help="nazwa modelu dla --provider openai (domyślnie JUDGE_MODEL)")
    p.add_argument("--base-url", help="adres API (domyślnie JUDGE_BASE_URL albo Ollama http://localhost:11434/v1)")
    p.add_argument("--no-think", action="store_true", help="model bez ukrytego rozumowania (szybciej)")
    p.add_argument("--limit", type=int, default=0, help="tylko pierwsze N ofert zestawu (próba); 0 = całość (400)")
    p.add_argument("--max-input-tokens", type=int, default=0, help="twardy limit kosztu dla płatnych API (0 = bez)")
    p.add_argument("--redo", action="store_true", help="oceń ponownie oferty już ocenione tym modelem")
    p.add_argument("--input", help="zestaw testowy z pliku JSONL (bez bazy, np. na komputerze z modelem lokalnym)")
    p.add_argument("--output", help="plik JSONL z werdyktami dla --input (domyślnie verdicts_<model>.jsonl)")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_judge)

    p = sub.add_parser("judge-export", help="Test modeli: zestaw testowy do pliku JSONL (dla modelu lokalnego)")
    p.add_argument("--output", default="test_set.jsonl")
    p.add_argument(
        "--scope",
        choices=["none", "basic", "all"],
        help="zamiast zestawu 400: wszystkie aktywne oferty (strona + czekające)",
    )
    p.set_defaults(func=cmd_judge_export)

    p = sub.add_parser("judge-compare", help="Test modeli: porównanie werdyktów dwóch modeli na tych samych ofertach")
    p.add_argument("--a", required=True, help="model A, np. claude-haiku-5-5")
    p.add_argument("--b", required=True, help="model B, np. gemma4:27b")
    p.set_defaults(func=cmd_judge_compare)

    p = sub.add_parser("tr-export", help="Test tłumaczeń: oferty z opisem Haiku do pliku JSONL (model lokalny)")
    p.add_argument("--output", default="tr_set.jsonl")
    p.add_argument("--n", type=int, default=20)
    p.set_defaults(func=cmd_tr_export)

    p = sub.add_parser("tr-run", help="Test tłumaczeń: opisy z pliku modelem zgodnym z OpenAI (bez bazy)")
    p.add_argument("--input", default="tr_set.jsonl")
    p.add_argument("--output")
    p.add_argument("--model")
    p.add_argument("--base-url")
    p.add_argument("--no-think", action="store_true", help="model bez ukrytego rozumowania (szybciej)")
    p.set_defaults(func=cmd_tr_run)

    p = sub.add_parser("tr-compare", help="Test tłumaczeń: Markdown z opisem Haiku i modelu lokalnego obok siebie")
    p.add_argument("--input", default="tr_set.jsonl")
    p.add_argument("--output", required=True, help="plik z tr-run")
    p.add_argument("--md", default="tr_porownanie.md")
    p.set_defaults(func=cmd_tr_compare)

    p = sub.add_parser("spotcheck", help="Nocny przegląd losowych zatwierdzonych ofert na stronach źródeł")
    p.add_argument("--n", type=int, default=30)
    p.add_argument("--dry-run", action="store_true", help="tylko sprawdź, nic nie zapisuj")
    p.set_defaults(func=cmd_spotcheck)

    p = sub.add_parser("enrich", help="Firmowe kontakty pracodawców ze stron www (tylko adresy ogólne)")
    p.add_argument("--limit", type=int, default=150)
    p.set_defaults(func=cmd_enrich)

    p = sub.add_parser("careers", help="Skan stron firm z katalogu: zakładka z ofertami pracy (bez AI)")
    p.add_argument("--limit", type=int, default=3000, help="ile domen")
    p.add_argument("--country", default=None, help="np. CH")
    p.add_argument("--workers", type=int, default=8)
    p.set_defaults(func=cmd_careers)

    p = sub.add_parser("adzuna-probe", help="Próba danych Adzuna (raport, bez zapisu)")
    p.set_defaults(func=cmd_adzuna_probe)

    p = sub.add_parser("ats-discover", help="Szuka firm w Recruitee/Greenhouse/Personio, dodaje źródła")
    p.add_argument("--limit", type=int, default=5000)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--apply", action="store_true", help="zapisz znalezione jako źródła")
    p.set_defaults(func=cmd_ats_discover)

    p = sub.add_parser("osm", help="Katalog pracodawców (hotele, schroniska, restauracje) z OpenStreetMap")
    p.add_argument("--country", nargs="+", default=["CH"], help="kody krajów, np. CH AT NO")
    p.add_argument("--no-restaurants", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_osm)

    p = sub.add_parser("kraz", help="Import agencji kierujących do pracy za granicą z rejestru KRAZ")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_kraz)

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    load_dotenv()
    return args.func(args, Settings.from_env())


if __name__ == "__main__":
    sys.exit(main())
