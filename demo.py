"""Demonstra a agenda SQLite com dados fictícios, sem iniciar o agente de voz."""

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import db


def demonstrar():
    dia = (date.today() + timedelta(days=1)).isoformat()
    hora = "10:00"
    db.init_db()
    livres = db.horarios_disponiveis(dia)
    print(f"Agenda de {dia} | dados fictícios | SQLite temporário")
    print(f"Antes ({len(livres)} livres): {', '.join(livres)}")
    if hora not in livres:
        raise SystemExit("O horário inicial deveria estar livre.")

    ok, mensagem = db.agendar("Ana", "Luna", dia, hora)
    print(f"Ana e Luna às {hora}: {mensagem}")
    if not ok:
        raise SystemExit("A primeira reserva falhou.")

    ok, mensagem = db.agendar("Bruno", "Bento", dia, hora)
    print(f"Bruno e Bento às {hora}: {mensagem}")
    if ok:
        raise SystemExit("A agenda aceitou uma reserva duplicada.")

    with db.get_conn() as conn:
        reservas = conn.execute(
            "SELECT tutor, pet FROM agendamentos WHERE data = ? AND hora = ?",
            (dia, hora),
        ).fetchall()
    restantes = db.horarios_disponiveis(dia)
    esperados = [h for h in livres if h != hora]
    if reservas != [("Ana", "Luna")] or restantes != esperados:
        raise SystemExit("A reserva original ou os horários restantes estão incorretos.")

    tutor, pet = reservas[0]
    print(f"Conflito confirmado. Reserva mantida para {tutor} e {pet} às {hora}.")
    print(f"Depois ({len(restantes)} livres): {', '.join(restantes)}")


def main():
    with TemporaryDirectory(prefix="vet-demo-") as pasta:
        anterior = db.DB_PATH
        try:
            db.DB_PATH = str(Path(pasta) / "demo.db")
            demonstrar()
        finally:
            db.DB_PATH = anterior


if __name__ == "__main__":
    main()
