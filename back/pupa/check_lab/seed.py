try:
    from .lab1_fields import LAB1, LAB1_FIELDS  # запуск как пакет: python -m unittest check_lab.tests_db
except ImportError:
    from lab1_fields import LAB1, LAB1_FIELDS   # запуск из папки:
"""
Подготовка одинаковых данных для всех
С помощью seed мы принимаем значения из БД и взаимодействуем с ней(записываем данные,
получаем их и проверяем); грубо говоря, мы подготавляваем и наполняем БД начальными данными
conn.transaction() - выполнение транзакции с учетом ACID
conn - соединение с бд; execute - метод выполнения SQL-запроса
% - placeholder для значений
"""

""" 1. Обращаемся к бд, создаем или находим существующую лабу
    2. Получаем ее id
    3. Добавляем или обновляем поля лабы
    4. Возвращаем id функции
"""
def seed_lab(conn, lab: dict, fields: list) -> int:
    """Идемпотентно: создаёт лабораторную по checker_key и приводит её поля к списку fields."""
    with conn.transaction():
        lab_id = conn.execute("""
            INSERT INTO labs (title, description, checker_key)
            VALUES (%(title)s, %(description)s, %(checker_key)s)
            ON CONFLICT (checker_key) DO UPDATE SET checker_key = EXCLUDED.checker_key
            RETURNING id""", lab).fetchone()[0] # название при повторе НЕ перезаписываем
        for pos, (key, label, ftype, req) in enumerate(fields, start=1):
            conn.execute("""
                INSERT INTO lab_fields (lab_id, field_key, label, field_type, position, required)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (lab_id, field_key) DO UPDATE
                SET label = EXCLUDED.label, field_type = EXCLUDED.field_type,
                    position = EXCLUDED.position, required = EXCLUDED.required""",
                (lab_id, key, label, ftype, pos, req))
    return lab_id

""" 1. Создаем или находим тестовую группу(group id -> id тестовой группы)
    2. Ищем тестового студента(row -> содержит id или None)
    3. Создаем студента, если его нет(user id)
    4. Создаем черновик отчета(report id)
"""
def seed_dev(conn, lab_id: int) -> int:
    """ТОЛЬКО для локальной/тестовой БД: группа, студент, черновик отчёта."""
    with conn.transaction():
        gid = conn.execute("""INSERT INTO groups (name) VALUES ('ТЕСТ-001')
                              ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
                              RETURNING id""").fetchone()[0]
        row = conn.execute("SELECT id FROM users WHERE login = 'test_student'").fetchone()
        uid = row[0] if row else conn.execute("""
            INSERT INTO users (role, login, password_hash, last_name, first_name, group_id)
            VALUES ('student', 'test_student', crypt('test', gen_salt('bf')), 'Тестов', 'Тест', %s)
            RETURNING id""", (gid,)).fetchone()[0]
        rid = conn.execute("""
            INSERT INTO lab_reports (student_id, lab_id) VALUES (%s, %s)
            ON CONFLICT (student_id, lab_id) DO UPDATE SET student_id = EXCLUDED.student_id
            RETURNING id""", (uid, lab_id)).fetchone()[0]
    return rid