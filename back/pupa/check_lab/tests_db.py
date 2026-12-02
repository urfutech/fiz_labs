"""
Тесты слоя БД: lab1_fields.py, seed.py, repo.py.
Проверка: Правильность работы слоя БД, а также правильность взаимодействия
Python-функций с PostgreSQL
Работают ТОЛЬКО на тестовой базе
Адрес берётся из переменной окружения TEST_DATABASE_URL, например:
    postgresql://admin:ПАРОЛЬ@localhost:5434/fizlab_test
"""
import os
import unittest
from dataclasses import dataclass

import psycopg


try:
    from . import repo, seed                       # запуск как пакет: python -m unittest check_lab.tests_db
    from .lab1_fields import LAB1, LAB1_FIELDS
except ImportError:
    import repo, seed                              # запуск из папки: python -m unittest tests_db
    from lab1_fields import LAB1, LAB1_FIELDS

DSN = os.environ.get("TEST_DATABASE_URL")


@dataclass
class E:                      # то же, что будет FieldError в check_lab_1.py
    field_key: str
    error_type: str
    message: str


class TestFieldsList(unittest.TestCase):
    """Без БД: проверяем сам список полей."""

    def test_count(self):
        self.assertEqual(len(LAB1_FIELDS), 80)

    def test_keys_unique_and_clean(self):
        keys = [f[0] for f in LAB1_FIELDS]
        self.assertEqual(len(keys), len(set(keys)))
        for k in keys:
            self.assertRegex(k, r"^[A-Za-z0-9_]+$")
            self.assertLessEqual(len(k), 128)

    def test_types_allowed_by_db(self):
        for key, label, ftype, required in LAB1_FIELDS:
            self.assertIn(ftype, ("text", "number", "table", "file"), key)
            self.assertLessEqual(len(label), 255, key)

    def test_series_keys_present(self):
        keys = {f[0] for f in LAB1_FIELDS}
        for q in ("d", "h"):
            for n in range(1, 6):
                self.assertIn(f"{q}_{n}", keys)
                self.assertIn(f"{q}_dev_{n}", keys)
                self.assertIn(f"{q}_sq_{n}", keys)

    def test_passport(self):
        self.assertEqual(LAB1["checker_key"], "lab1_density")
        self.assertTrue(LAB1["title"])


@unittest.skipUnless(DSN, "TEST_DATABASE_URL не задан")
class TestDbLayer(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.conn = psycopg.connect(DSN, autocommit=True)
        name = cls.conn.execute("SELECT current_database()").fetchone()[0]
        if not name.endswith("_test"):
            cls.conn.close()
            raise RuntimeError(f"Отказ: база '{name}' не тестовая (имя должно кончаться на _test)")

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def setUp(self):
        self.conn.execute("TRUNCATE users, groups, labs RESTART IDENTITY CASCADE")
        self.lab_id = seed.seed_lab(self.conn, LAB1, LAB1_FIELDS)
        self.rid = seed.seed_dev(self.conn, self.lab_id)

    def count(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()[0]

    # ---------- seed ----------
    def test_seed_creates_lab_and_fields(self):
        self.assertEqual(self.count("SELECT count(*) FROM labs"), 1)
        self.assertEqual(self.count("SELECT count(*) FROM lab_fields WHERE lab_id=%s", self.lab_id),
                         len(LAB1_FIELDS))

    def test_seed_is_idempotent(self):
        again = seed.seed_lab(self.conn, LAB1, LAB1_FIELDS)
        self.assertEqual(again, self.lab_id)
        self.assertEqual(self.count("SELECT count(*) FROM labs"), 1)
        self.assertEqual(self.count("SELECT count(*) FROM lab_fields"), len(LAB1_FIELDS))

    def test_reseed_keeps_manual_title(self):
        self.conn.execute("UPDATE labs SET title='Правка' WHERE id=%s", (self.lab_id,))
        seed.seed_lab(self.conn, LAB1, LAB1_FIELDS)
        self.assertEqual(self.count("SELECT count(*) FROM labs WHERE title='Правка'"), 1)

    def test_positions_follow_list_order(self):
        keys = [r[0] for r in self.conn.execute(
            "SELECT field_key FROM lab_fields WHERE lab_id=%s ORDER BY position", (self.lab_id,))]
        self.assertEqual(keys, [f[0] for f in LAB1_FIELDS])

    def test_seed_dev_is_idempotent(self):
        self.assertEqual(seed.seed_dev(self.conn, self.lab_id), self.rid)
        self.assertEqual(self.count("SELECT count(*) FROM users"), 1)

    # ---------- get_report / get_values ----------
    def test_get_report(self):
        r = repo.get_report(self.conn, self.rid)
        self.assertEqual((r["lab_id"], r["status"], r["checker_key"]),
                         (self.lab_id, "draft", "lab1_density"))

    def test_get_report_missing(self):
        self.assertIsNone(repo.get_report(self.conn, 99999))

    def test_get_values_has_all_keys_with_none(self):
        v = repo.get_values(self.conn, self.rid, self.lab_id)
        self.assertEqual(set(v), {f[0] for f in LAB1_FIELDS})
        self.assertTrue(all(x is None for x in v.values()))

    # ---------- save_values ----------
    def test_save_and_get(self):
        repo.save_values(self.conn, self.rid, self.lab_id, {"m": "47,27", "d_1": 15.94})
        v = repo.get_values(self.conn, self.rid, self.lab_id)
        self.assertEqual((v["m"], v["d_1"], v["d_2"]), ("47,27", "15.94", None))

    def test_save_overwrites_without_duplicates(self):
        repo.save_values(self.conn, self.rid, self.lab_id, {"m": "1"})
        repo.save_values(self.conn, self.rid, self.lab_id, {"m": "2"})
        self.assertEqual(repo.get_values(self.conn, self.rid, self.lab_id)["m"], "2")
        self.assertEqual(self.count("SELECT count(*) FROM report_field_values WHERE report_id=%s",
                                    self.rid), 1)

    def test_save_unknown_field_writes_nothing(self):
        with self.assertRaises(repo.UnknownFields) as cm:
            repo.save_values(self.conn, self.rid, self.lab_id, {"m": "1", "zzz": "2"})
        self.assertEqual(cm.exception.args[0], ["zzz"])
        self.assertEqual(self.count("SELECT count(*) FROM report_field_values"), 0)

    def test_save_none_value(self):
        repo.save_values(self.conn, self.rid, self.lab_id, {"m": "1"})
        repo.save_values(self.conn, self.rid, self.lab_id, {"m": None})
        self.assertIsNone(repo.get_values(self.conn, self.rid, self.lab_id)["m"])

    # ---------- replace_errors ----------
    def test_errors_create_missing_value_row(self):
        repo.replace_errors(self.conn, self.rid, self.lab_id, [E("d_3", "missing", "Не заполнено")])
        row = self.conn.execute("""
            SELECT v.value, e.error_type, e.message FROM report_field_errors e
            JOIN report_field_values v ON v.id = e.value_id""").fetchall()
        self.assertEqual(row, [(None, "missing", "Не заполнено")])

    def test_errors_replace_not_accumulate(self):
        errs = [E("m", "not_number", "Введите число"), E("d_3", "missing", "Пусто")]
        repo.replace_errors(self.conn, self.rid, self.lab_id, errs)
        repo.replace_errors(self.conn, self.rid, self.lab_id, errs)
        self.assertEqual(self.count("SELECT count(*) FROM report_field_errors"), 2)
        repo.replace_errors(self.conn, self.rid, self.lab_id, [E("m", "wrong_value", "x")])
        self.assertEqual(self.count("SELECT count(*) FROM report_field_errors"), 1)

    def test_two_errors_on_same_field(self):
        repo.replace_errors(self.conn, self.rid, self.lab_id,
                            [E("d_3", "missing", "a"), E("d_3", "wrong_value", "b")])
        self.assertEqual(self.count("SELECT count(*) FROM report_field_errors"), 2)

    def test_unknown_key_rolls_back_everything(self):
        repo.replace_errors(self.conn, self.rid, self.lab_id, [E("m", "not_number", "a")])
        with self.assertRaises(RuntimeError):
            repo.replace_errors(self.conn, self.rid, self.lab_id,
                                [E("d_1", "missing", "b"), E("nope", "x", "y")])
        msgs = [r[0] for r in self.conn.execute("SELECT message FROM report_field_errors")]
        self.assertEqual(msgs, ["a"])                       # прежние ошибки целы

    def test_empty_list_clears(self):
        repo.replace_errors(self.conn, self.rid, self.lab_id, [E("m", "not_number", "a")])
        repo.replace_errors(self.conn, self.rid, self.lab_id, [])
        self.assertEqual(self.count("SELECT count(*) FROM report_field_errors"), 0)

    def test_audit_written(self):
        repo.replace_errors(self.conn, self.rid, self.lab_id, [E("m", "x", "y")])
        row = self.conn.execute("""SELECT action, entity, entity_id, payload_json
                                   FROM audit_log""").fetchall()
        self.assertEqual(row, [("auto_check", "lab_report", self.rid, {"errors": 1})])

    def test_errors_of_other_report_untouched(self):
        other_student = self.conn.execute("""
            INSERT INTO users (role, login, password_hash, last_name, first_name)
            VALUES ('student', 'other', 'x', 'Иванов', 'Иван') RETURNING id""").fetchone()[0]
        rid2 = self.conn.execute("INSERT INTO lab_reports (student_id, lab_id) VALUES (%s,%s) RETURNING id",
                                 (other_student, self.lab_id)).fetchone()[0]
        repo.replace_errors(self.conn, rid2, self.lab_id, [E("m", "x", "чужая")])
        repo.replace_errors(self.conn, self.rid, self.lab_id, [])
        self.assertEqual(self.count("SELECT count(*) FROM report_field_errors"), 1)


if __name__ == "__main__":
    unittest.main()