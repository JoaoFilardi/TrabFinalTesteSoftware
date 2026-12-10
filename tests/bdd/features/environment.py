import tempfile
from collections.abc import Generator
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db, seed_default_services
from app.main import app


def before_scenario(context, scenario):
    """Inicializa um banco SQLite limpo e isolado antes de cada cenário BDD."""
    context._tmpdir = tempfile.TemporaryDirectory()
    db_path = Path(context._tmpdir.name) / "bdd_test.db"
    context._engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=context._engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=context._engine, future=True
    )

    seed_db = TestingSessionLocal()
    try:
        seed_default_services(seed_db)
    finally:
        seed_db.close()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    context.client = TestClient(app)
    context.client.__enter__()
    context.future_date = (date.today() + timedelta(days=10)).isoformat()
    context.past_date = (date.today() - timedelta(days=2)).isoformat()
    context.last_response = None
    context.last_appointment_id = None
    context.services_by_name = {}


def after_scenario(context, scenario):
    """Limpa recursos após cada cenário."""
    if hasattr(context, "client"):
        context.client.__exit__(None, None, None)
    app.dependency_overrides.clear()
    if hasattr(context, "_engine"):
        context._engine.dispose()
    if hasattr(context, "_tmpdir"):
        context._tmpdir.cleanup()
