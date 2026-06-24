from app.db.session import SessionLocal, init_db
from app.services.watchlists import load_seed_watchlist


def main() -> None:
    init_db()
    with SessionLocal() as db:
        load_seed_watchlist(db)


if __name__ == "__main__":
    main()
