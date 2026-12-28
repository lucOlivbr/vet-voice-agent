import tempfile
import unittest
from pathlib import Path
from datetime import date, timedelta

import db


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.previous_path = db.DB_PATH
        db.DB_PATH = str(Path(self.directory.name) / 'test.db')
        db.init_db()
        self.date = (date.today() + timedelta(days=1)).isoformat()
        self.next_date = (date.today() + timedelta(days=2)).isoformat()

    def tearDown(self):
        db.DB_PATH = self.previous_path
        self.directory.cleanup()

    def test_initial_slots(self):
        self.assertEqual(db.horarios_disponiveis(self.date), [f'{h:02d}:00' for h in range(8, 18)])

    def test_booking_removes_slot(self):
        self.assertTrue(db.agendar('Tutor fictício', 'Pet teste', self.date, '09:00')[0])
        self.assertNotIn('09:00', db.horarios_disponiveis(self.date))

    def test_duplicate_slot_is_rejected_without_overwriting(self):
        self.assertTrue(db.agendar('Primeiro', 'Pet A', self.date, '10:00')[0])
        self.assertFalse(db.agendar('Segundo', 'Pet B', self.date, '10:00')[0])
        with db.get_conn() as conn:
            rows = conn.execute('SELECT tutor FROM agendamentos').fetchall()
        self.assertEqual(rows, [('Primeiro',)])

    def test_same_time_on_another_date_is_available(self):
        db.agendar('Tutor', 'Pet', self.date, '10:00')
        self.assertIn('10:00', db.horarios_disponiveis(self.next_date))

    def test_user_text_is_treated_as_data(self):
        name = "Teste'); DROP TABLE agendamentos; --"
        self.assertTrue(db.agendar(name, 'Pet', self.date, '11:00')[0])
        with db.get_conn() as conn:
            self.assertEqual(conn.execute('SELECT tutor FROM agendamentos').fetchone()[0], name)

    def test_initialization_is_idempotent(self):
        db.agendar('Tutor', 'Pet', self.date, '12:00')
        db.init_db()
        self.assertNotIn('12:00', db.horarios_disponiveis(self.date))

    def test_noncanonical_time_normalized(self):
        self.assertTrue(db.agendar('Tutor', 'Pet', self.date, '9:00')[0])
        self.assertFalse(db.agendar('Outro', 'Pet B', self.date, '09:00')[0])
        self.assertNotIn('09:00', db.horarios_disponiveis(self.date))
        with db.get_conn() as conn:
            self.assertEqual(conn.execute('SELECT hora FROM agendamentos').fetchall(), [('09:00',)])

    def test_legacy_slot_not_rebooked(self):
        with db.get_conn() as conn:
            conn.execute("INSERT INTO agendamentos (tutor, pet, data, hora, criado_em) VALUES (?,?,?,?,?)",
                         ('Tutor antigo', 'Pet', self.date, '9:00', 'teste'))
        self.assertNotIn('09:00', db.horarios_disponiveis(self.date))
        self.assertFalse(db.agendar('Outro', 'Pet B', self.date, '09:00')[0])

    def test_invalid_and_past_dates(self):
        for invalid in ('2026-02-30', '20261228', 'texto',
                        (date.today() - timedelta(days=1)).isoformat()):
            with self.subTest(invalid=invalid):
                self.assertFalse(db.agendar('Tutor', 'Pet', invalid, '09:00')[0])
                with self.assertRaises(ValueError):
                    db.horarios_disponiveis(invalid)

    def test_invalid_hours(self):
        for invalid in ('07:00', '18:00', '09:30', '9:0', '', 'abc'):
            with self.subTest(invalid=invalid):
                self.assertFalse(db.agendar('Tutor', 'Pet', self.date, invalid)[0])
        self.assertEqual(len(db.horarios_disponiveis(self.date)), 10)

    def test_invalid_names(self):
        for invalid in ('', '   ', 'a' * 121, 'Tutor\nNome'):
            with self.subTest(invalid=invalid):
                self.assertFalse(db.agendar(invalid, 'Pet', self.date, '09:00')[0])
                self.assertFalse(db.agendar('Tutor', invalid, self.date, '09:00')[0])

    def test_names_are_trimmed(self):
        self.assertTrue(db.agendar('  Tutor  ', ' Pet ', self.date, '09:00')[0])
        with db.get_conn() as conn:
            self.assertEqual(conn.execute('SELECT tutor, pet FROM agendamentos').fetchone(),
                             ('Tutor', 'Pet'))


if __name__ == '__main__':
    unittest.main()
