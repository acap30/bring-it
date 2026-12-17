import logging
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.exc import OperationalError

from app.infrastructure.database.engine import get_engine

logger = logging.getLogger(__name__)

ALEMBIC_INI = Path(__file__).resolve().parents[3] / "alembic.ini"


def ensure_schema_up_to_date() -> None:
    """Refuse to run against a database whose schema doesn't match the code."""
    expected = ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()
    try:
        with get_engine().connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
    except OperationalError:
        # Starting without a database is allowed; /health reports the outage.
        logger.warning("Database unreachable; skipping the schema version check.")
        return
    if current != expected:
        raise RuntimeError(
            f"Database is at revision {current}, code expects {expected}; "
            "run `alembic upgrade head` (or set SKIP_SCHEMA_CHECK=true)."
        )
