import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime

DB_PATH = "clinica.db"
SLOTS = tuple(f"{h:02d}:00" for h in range(8, 18))
MAX_NAME_LENGTH = 120


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agendamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tutor TEXT NOT NULL,
                pet TEXT NOT NULL,
                data TEXT NOT NULL,
                hora TEXT NOT NULL,
                criado_em TEXT NOT NULL,
                UNIQUE(data, hora)
            )
        """)
        conn.execute("PRAGMA journal_mode=WAL")


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _parse_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError("Informe uma data válida no formato YYYY-MM-DD.") from None
    if parsed.isoformat() != value:
        raise ValueError("Informe uma data válida no formato YYYY-MM-DD.")
    if parsed < date.today():
        raise ValueError("A data não pode estar no passado.")
    return parsed


def _normalize_hour(value):
    match = re.fullmatch(r"([0-9]{1,2}):00", value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Informe um horário de hora cheia, entre 08:00 e 17:00.")
    normalized = f"{int(match.group(1)):02d}:00"
    if normalized not in SLOTS:
        raise ValueError("Informe um horário de hora cheia, entre 08:00 e 17:00.")
    return normalized


def _normalize_name(value):
    if not isinstance(value, str):
        raise ValueError("Informe os nomes do tutor e do pet.")
    value = value.strip()
    if not value or len(value) > MAX_NAME_LENGTH or any(not ch.isprintable() for ch in value):
        raise ValueError("Informe nomes válidos do tutor e do pet (até 120 caracteres).")
    return value


def _free_time(parsed_date, slot):
    scheduled = datetime.combine(parsed_date, datetime.strptime(slot, "%H:%M").time())
    return scheduled > datetime.now()


def _occupied(conn, data):
    # Treat older entries such as 9:00 as occupying 09:00 too. Do not
    # rewrite or delete existing rows automatically.
    hours = set()
    for (value,) in conn.execute("SELECT hora FROM agendamentos WHERE data = ?", (data,)):
        try:
            hours.add(_normalize_hour(value))
        except ValueError:
            continue
    return hours


def horarios_disponiveis(data: str) -> list[str]:
    parsed = _parse_date(data)
    with get_conn() as conn:
        ocupados = _occupied(conn, parsed.isoformat())
    return [slot for slot in SLOTS if slot not in ocupados and _free_time(parsed, slot)]


def agendar(tutor: str, pet: str, data: str, hora: str) -> tuple[bool, str]:
    try:
        tutor = _normalize_name(tutor)
        pet = _normalize_name(pet)
        parsed = _parse_date(data)
        data = parsed.isoformat()
        hora = _normalize_hour(hora)
        if not _free_time(parsed, hora):
            return False, "O horário informado já passou."
    except ValueError as error:
        return False, str(error)

    try:
        with get_conn() as conn:
            # Acquire a write transaction before checking old and new slots.
            conn.execute("BEGIN IMMEDIATE")
            if hora in _occupied(conn, data):
                return False, "Esse horário acabou de ser ocupado."
            if not _free_time(parsed, hora):
                return False, "O horário informado já passou."
            conn.execute(
                "INSERT INTO agendamentos (tutor, pet, data, hora, criado_em) VALUES (?,?,?,?,?)",
                (tutor, pet, data, hora, datetime.now().isoformat())
            )
        return True, "Agendamento confirmado."
    except sqlite3.IntegrityError:
        return False, "Esse horário acabou de ser ocupado."
