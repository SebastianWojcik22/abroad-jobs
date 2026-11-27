"""CLI: python -m app <komenda>. Każdy krok pipeline'u da się wywołać ręcznie, z cron i z n8n."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from app.config import Settings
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
    log.error("Ingest zostanie dodany w Fazie 1 (źródło: %s).", args.source or "wszystkie")
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app", description="Silnik abroad-jobs")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("fx", help="Pobierz kursy NBP (tabela A) i zapisz do fx_rates")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_fx)

    p = sub.add_parser("sources", help="Lista dostępnych adapterów źródeł")
    p.set_defaults(func=cmd_sources)

    p = sub.add_parser("ingest", help="Pobierz oferty (Faza 1)")
    p.add_argument("--source", help="slug źródła, np. jobtech_se; domyślnie wszystkie włączone")
    p.set_defaults(func=cmd_ingest)

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return args.func(args, Settings.from_env())


if __name__ == "__main__":
    sys.exit(main())
