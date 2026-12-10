from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    """Base declarativa para os modelos ORM."""


def _make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine = _make_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    """Fornece uma sessão de banco de dados por requisição."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None) -> None:
    """Cria as tabelas caso ainda não existam."""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=target_engine or engine)


DEFAULT_SERVICES = [
    {
        "name": "Corte de Cabelo",
        "description": "Corte tradicional ou moderno com lavagem e finalização.",
        "price": 50.00,
        "duration_minutes": 30,
    },
    {
        "name": "Barba Completa",
        "description": "Modelagem de barba com toalha quente e óleo hidratante.",
        "price": 40.00,
        "duration_minutes": 30,
    },
    {
        "name": "Corte + Barba",
        "description": "Pacote completo de corte de cabelo e barba.",
        "price": 80.00,
        "duration_minutes": 60,
    },
    {
        "name": "Hidratação Capilar",
        "description": "Tratamento nutritivo profundo para fortalecimento dos fios.",
        "price": 70.00,
        "duration_minutes": 45,
    },
    {
        "name": "Massagem Relaxante",
        "description": "Sessão de massagem corporal para alívio de tensões.",
        "price": 120.00,
        "duration_minutes": 60,
    },
]


def seed_default_services(db: Session) -> None:
    """Popula serviços iniciais caso a tabela de serviços esteja vazia."""
    from app.models import ServiceModel

    if db.query(ServiceModel).count() == 0:
        for item in DEFAULT_SERVICES:
            db.add(ServiceModel(**item))
        db.commit()
