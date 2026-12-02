from psycopg.types.json import Jsonb

"""
Repo работает с данными конкретного студента и вызывается на каждое действие
checker_key - ключ, определяющий какой алгоритм использовать
FOR UPDATE - блокирует строки отчета
"""
class UnknownFields(Exception): #Создание собственного класса для обнаруженных ошибок
    pass

""" 1. Функция получает id отчета и ищет его в БД
    2. Получаем 4 значения по id: id лабы, статус отчета, id студента, ключ проверяющец функции
    3. Выводим данные словарем"""
def get_report(conn, report_id):
    """-> dict(lab_id, status, student_id, checker_key) или None."""
    row = conn.execute("""
        SELECT r.lab_id, r.status, r.student_id, l.checker_key
        FROM lab_reports r JOIN labs l ON l.id = r.lab_id
        WHERE r.id = %s""", (report_id,)).fetchone()
    if row is None:
        return None
    return dict(zip(("lab_id", "status", "student_id", "checker_key"), row))

"""Функция получает все поля лабораторной и значения, которые студент заполнил"""
def get_values(conn, report_id, lab_id) -> dict:
    rows = conn.execute("""
        SELECT f.field_key, v.value
        FROM lab_fields f
        LEFT JOIN report_field_values v ON v.field_id = f.id AND v.report_id = %s
        WHERE f.lab_id = %s""", (report_id, lab_id)).fetchall()
    return dict(rows)

""" 1. Получаем допустимые поля(known)
    2. Проверка на неизвестные поля(ошибка UnknownFields)
    3. Записываем значения в БД и обновляем дату изменения отчета
"""
def save_values(conn, report_id, lab_id, values: dict):
    known = {k for (k,) in conn.execute(
        "SELECT field_key FROM lab_fields WHERE lab_id = %s", (lab_id,))}
    unknown = set(values) - known
    if unknown:
        raise UnknownFields(sorted(unknown))
    with conn.transaction():
        for key, val in values.items():
            val = None if val is None else str(val)
            conn.execute("""
                INSERT INTO report_field_values (report_id, field_id, value)
                SELECT %s, f.id, %s FROM lab_fields f
                WHERE f.lab_id = %s AND f.field_key = %s
                ON CONFLICT (report_id, field_id) DO UPDATE SET value = EXCLUDED.value""",
                (report_id, val, lab_id, key))
        conn.execute("UPDATE lab_reports SET updated_at = now() WHERE id = %s", (report_id,))


""" 1. Блокируем отчет, чтобы другие процессы одновременно не изменяли его
    2. Удаляем старые ошибки, связанные с отчетом ,чтобы заменить их
    3. Записываем ошибки, привязывая к конкретному значению поля(cur)
    4. Записываем событие в журналкра"""
def replace_errors(conn, report_id, lab_id, errors, actor_id=None):
    with conn.transaction():
        conn.execute("SELECT 1 FROM lab_reports WHERE id = %s FOR UPDATE", (report_id,))
        conn.execute("""DELETE FROM report_field_errors e USING report_field_values v
                        WHERE e.value_id = v.id AND v.report_id = %s""", (report_id,))
        for e in errors:
            conn.execute("""
                INSERT INTO report_field_values (report_id, field_id)
                SELECT %s, f.id FROM lab_fields f WHERE f.lab_id = %s AND f.field_key = %s
                ON CONFLICT (report_id, field_id) DO NOTHING""",
                (report_id, lab_id, e.field_key))
            cur = conn.execute("""
                INSERT INTO report_field_errors (value_id, error_type, message)
                SELECT v.id, %s, %s FROM report_field_values v
                JOIN lab_fields f ON f.id = v.field_id
                WHERE v.report_id = %s AND f.field_key = %s""",
                (e.error_type, e.message, report_id, e.field_key))
            if cur.rowcount != 1:
                raise RuntimeError(f"неизвестный field_key: {e.field_key}")
        conn.execute("""INSERT INTO audit_log (actor_id, action, entity, entity_id, payload_json)
                        VALUES (%s, 'auto_check', 'lab_report', %s, %s)""",
                     (actor_id, report_id, Jsonb({"errors": len(errors)})))