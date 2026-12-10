import os
from datetime import time

DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./agendafacil.db")

# Horário de funcionamento padrão do estabelecimento (complemento documentado às RNs)
OPENING_TIME: time = time(8, 0)
CLOSING_TIME: time = time(18, 0)
SLOT_STEP_MINUTES: int = 30
