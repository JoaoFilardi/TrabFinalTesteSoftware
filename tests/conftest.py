from collections.abc import Generator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db, seed_default_services
from app.main import app


@pytest.fixture()
def db_session_factory(tmp_path):
    """Cria um banco SQLite isolado em disco temporário para cada teste."""
    db_file = tmp_path / "test_agendafacil.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=engine, future=True
    )

    seed_db = TestingSessionLocal()
    try:
        seed_default_services(seed_db)
    finally:
        seed_db.close()

    yield TestingSessionLocal
    engine.dispose()


@pytest.fixture()
def client(db_session_factory) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def future_date() -> str:
    return (date.today() + timedelta(days=7)).isoformat()
