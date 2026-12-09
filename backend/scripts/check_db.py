import sys
from pathlib import Path

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings


def main() -> None:
    engine = create_engine(settings.database_url)
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()
    print(f"Database SELECT 1: {result}")


if __name__ == "__main__":
    main()
