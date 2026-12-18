from contextlib import contextmanager
import logging
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from config.settings import get_settings

logger = logging.getLogger("tradingbot.database")

settings = get_settings()
DATABASE_URL = (
    f"postgresql://{quote_plus(settings.db_user)}:{quote_plus(settings.db_password)}"
    f"@{settings.db_host}:{settings.db_port}/{settings.db_name}"
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def use_session():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ensure_schema() -> None:
    """Create tables and the indexes the upserts rely on.

    create_all does not alter an existing database, so the old candle
    uniqueness rule (symbol + timestamp, with no timeframe) is replaced here.
    """
    from DataLair.models.Account import Account  # noqa: F401
    from DataLair.models.Fibonachi import Fibonacci  # noqa: F401
    from DataLair.models.Liquidity import Liquidity  # noqa: F401
    from DataLair.models.MarketDataModel import MarketData  # noqa: F401
    from DataLair.models.MarketStructure import MarketStructure  # noqa: F401
    from DataLair.models.Order import Order  # noqa: F401
    from DataLair.models.OrderBlock import OrderBlock  # noqa: F401
    from DataLair.models.OrderFlow import OrderFlow  # noqa: F401
    from DataLair.models.Person import Person  # noqa: F401
    from DataLair.models.Position import Position  # noqa: F401
    from DataLair.models.Setup import Setup  # noqa: F401
    from DataLair.models.Strategy import Strategy  # noqa: F401
    from DataLair.models.Symbol import Symbol  # noqa: F401
    from DataLair.models.User import User  # noqa: F401

    Base.metadata.create_all(bind=engine)

    statements = [
        """
        DELETE FROM market_structure AS extra
        USING market_structure AS keep
        WHERE extra."MarketStructureID" > keep."MarketStructureID"
          AND extra."MarketDataID" = keep."MarketDataID"
          AND extra."TimeFrame" = keep."TimeFrame"
          AND extra."Type" = keep."Type"
        """,
        """
        DELETE FROM market_data AS extra
        USING market_data AS keep
        WHERE extra."MarketDataID" < keep."MarketDataID"
          AND extra."SymbolID" = keep."SymbolID"
          AND extra."TimeFrame" = keep."TimeFrame"
          AND extra."Timestamp" = keep."Timestamp"
        """,
        "ALTER TABLE market_data DROP CONSTRAINT IF EXISTS uix_symbol_timestamp",
        "DROP INDEX IF EXISTS uix_symbol_timestamp",
        "ALTER TABLE market_structure DROP CONSTRAINT IF EXISTS unique_market_structure",
        "DROP INDEX IF EXISTS unique_market_structure",
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uix_symbol_timeframe_timestamp
        ON market_data ("SymbolID", "TimeFrame", "Timestamp")
        """,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uix_structure_candle_type_tf
        ON market_structure ("MarketDataID", "TimeFrame", "Type")
        """,
        """
        CREATE INDEX IF NOT EXISTS ix_market_data_symbol_tf_ts
        ON market_data ("SymbolID", "TimeFrame", "Timestamp")
        """,
        """
        CREATE INDEX IF NOT EXISTS ix_market_structure_tf_ts
        ON market_structure ("TimeFrame", "Timestamp")
        """,
        'ALTER TABLE market_data ADD COLUMN IF NOT EXISTS "TakerBuyVolume" double precision',
        'ALTER TABLE order_blocks ADD COLUMN IF NOT EXISTS "MarketDataID" integer',
        'ALTER TABLE order_blocks ADD COLUMN IF NOT EXISTS "TimeFrame" character varying(10)',
        'ALTER TABLE order_blocks ADD COLUMN IF NOT EXISTS "Timestamp" timestamp with time zone',
        'ALTER TABLE order_blocks ADD COLUMN IF NOT EXISTS "EndTimestamp" timestamp with time zone',
        'ALTER TABLE order_blocks ADD COLUMN IF NOT EXISTS "ZoneHigh" double precision',
        'ALTER TABLE order_blocks ADD COLUMN IF NOT EXISTS "ZoneLow" double precision',
        'ALTER TABLE order_blocks ALTER COLUMN "MarketStructureID" DROP NOT NULL',
        """
        CREATE INDEX IF NOT EXISTS ix_order_blocks_tf_ts
        ON order_blocks ("TimeFrame", "Timestamp")
        """,
        """
        CREATE INDEX IF NOT EXISTS ix_order_flow_tf_ts
        ON order_flow ("TimeFrame", "Timestamp")
        """,
        """
        CREATE INDEX IF NOT EXISTS ix_setups_symbol_tf
        ON setups ("SymbolID", "TimeFrame")
        """,
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    logger.info("database schema is ready")
