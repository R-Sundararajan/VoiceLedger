from contextlib import contextmanager
from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session


# Advisory locks are scoped to the database and released at commit or rollback.
LEDGER_LOCK = int.from_bytes(b"VLDGWRIT", "big")
MIGRATION_LOCK = int.from_bytes(b"VLDGSCMA", "big")


def postgres_url(value: str) -> URL:
    try:
        url = make_url(value.strip())
    except ArgumentError:
        raise ValueError("DATABASE_URL must be a PostgreSQL connection URL.") from None
    if (
        url.drivername not in ("postgres", "postgresql", "postgresql+psycopg")
        or not url.database
    ):
        raise ValueError("DATABASE_URL must name a PostgreSQL database.")
    return url.set(drivername="postgresql+psycopg")


def transaction_lock(connection, key: int) -> None:
    connection.exec_driver_sql("SET LOCAL lock_timeout = '10s'")
    connection.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"), {"key": key}
    )


class Database:
    def __init__(self, path: str, database_url: str = ""):
        self.postgres = bool(database_url)
        if self.postgres:
            url = postgres_url(database_url)
            options = {
                "connect_timeout": 10,
                "sslmode": url.query.get("sslmode", "verify-full"),
            }
            if options["sslmode"] == "verify-full" and "sslrootcert" not in url.query:
                options["sslrootcert"] = "system"
            self.engine = create_engine(
                url,
                connect_args=options,
                isolation_level="READ COMMITTED",
                pool_size=3,
                max_overflow=0,
                pool_timeout=10,
                pool_pre_ping=True,
                pool_recycle=300,
                hide_parameters=True,
            )
            return

        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(
            "sqlite:///" + str(Path(path).resolve()).replace("\\", "/"),
            connect_args={"check_same_thread": False, "timeout": 10},
        )

        @event.listens_for(self.engine, "connect")
        def configure(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA busy_timeout=10000")
            connection.execute("PRAGMA journal_mode=WAL")

    def migrate(self):
        cfg = Config()
        cfg.set_main_option(
            "script_location", str(Path(__file__).parents[1] / "migrations")
        )
        with self.engine.begin() as connection:
            if self.postgres:
                transaction_lock(connection, MIGRATION_LOCK)
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")

    @contextmanager
    def session(self, write=False):
        with Session(self.engine, expire_on_commit=False) as session:
            try:
                if write:
                    connection = session.connection()
                    if self.postgres:
                        # Cover new drafts, which have no row to lock, as well as
                        # review, idempotency lookup and aggregate receipt writes.
                        transaction_lock(connection, LEDGER_LOCK)
                    else:
                        connection.exec_driver_sql("BEGIN IMMEDIATE")
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise
