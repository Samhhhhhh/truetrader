import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal, init_db
from app.services.market_data import MarketDataService
from app.services.watchlists import load_seed_watchlist


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh stored market data for local TrueTrader symbols.")
    parser.add_argument("--timeframe", choices=["daily", "weekly", "monthly"], default="daily")
    parser.add_argument("--period", default="1y", help="Provider history period, such as 6mo, 1y, 2y, or 5y.")
    parser.add_argument("--limit", type=int, default=None, help="Refresh only the first N symbols.")
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        load_seed_watchlist(db)
        service = MarketDataService(db)
        symbols = service.list_symbols()
        if args.limit is not None:
            symbols = symbols[: max(args.limit, 0)]

        print(f"Refreshing {len(symbols)} symbols: timeframe={args.timeframe}, period={args.period}")
        for index, symbol in enumerate(symbols, start=1):
            label = f"{symbol.ticker} ({symbol.provider_symbol})"
            try:
                result = service.refresh_symbol(
                    symbol_id=symbol.id,
                    timeframe=args.timeframe,
                    period=args.period,
                )
            except Exception as exc:
                print(f"[{index}/{len(symbols)}] {label}: failed: {exc}")
                continue

            warning_text = f" warnings={'; '.join(result.warnings)}" if result.warnings else ""
            print(
                f"[{index}/{len(symbols)}] {label}: "
                f"candles={result.candles_upserted}, latest={result.latest_price_updated}, "
                f"fundamentals={result.fundamentals_updated}{warning_text}"
            )


if __name__ == "__main__":
    main()
