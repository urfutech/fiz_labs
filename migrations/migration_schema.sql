
-- Добавляем ключ лабораторной
ALTER TABLE labs
ADD COLUMN IF NOT EXISTS checker_key varchar(64) UNIQUE;

-- Создаём роль приложения, если её ещё нет
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'fizlab'
    ) THEN
        CREATE ROLE fizlab_app LOGIN
        PASSWORD '123';
    END IF;
END $$;

-- Выдаём права
GRANT USAGE ON SCHEMA public TO fizlab_app;
GRANT SELECT ON labs, lab_fields TO fizlab_app;
GRANT SELECT, UPDATE ON lab_reports TO fizlab_app;
GRANT SELECT, INSERT, UPDATE ON report_field_values TO fizlab_app;
GRANT SELECT, INSERT, DELETE ON report_field_errors TO fizlab_app;
GRANT INSERT ON audit_log TO fizlab_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO fizlab_app;
