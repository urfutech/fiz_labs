"""
Хранит список полей, куда студент вводит данные; затем seed записывает его в базу
"""

"""Паспорт(название и checker_key)"""
LAB1 = {
    "title": "Определение плотности твердых тел правильной формы",
    "description": None,
    "checker_key": "lab1_density",
}

LAB1_FIELDS = []          # (field_key, label, field_type, required)


def _add(key, label, ftype="text", required=True):
    LAB1_FIELDS.append((key, label, ftype, required))


# 1. Расчётная формула
for key, label in (("def_rho", "Что такое ⟨ρ⟩"), ("def_m", "Что такое m"),
                   ("def_d", "Что такое ⟨d⟩"), ("def_h", "Что такое ⟨h⟩")):
    _add(key, label)

# 2. Средства измерений + номер образца
_add("sample_num", "Образец №", "number")
for i in (1, 2, 3):
    _add(f"instr_{i}_name", f"Прибор {i}: наименование")
    _add(f"instr_{i}_range", f"Прибор {i}: предел измерений", "number")
    _add(f"instr_{i}_range_units", f"Прибор {i}: единицы предела")
    _add(f"instr_{i}_scale", f"Прибор {i}: цена деления", "number")
    _add(f"instr_{i}_scale_units", f"Прибор {i}: единицы цены деления")
    _add(f"instr_{i}_limit", f"Прибор {i}: предел основной погрешности", "number")
    _add(f"instr_{i}_limit_units", f"Прибор {i}: единицы погрешности")

# 3.1 Масса
_add("m", "m, г", "number")
_add("delta_m", "Δm, г", "number")

# 3.2 / 3.3 Диаметр и высота
SCALARS = (("mean", "среднее"), ("sum_sq", "сумма квадратов отклонений"),
           ("S", "среднее квадратичное отклонение"), ("eps", "граница случайной погрешности"),
           ("theta", "граница неисключённой систематической погрешности"),
           ("delta", "граница полной погрешности"),
           ("res_mean", "результат: среднее"), ("res_delta", "результат: погрешность"))
for q, name in (("d", "диаметра"), ("h", "высоты")):
    for n in range(1, 6):
        _add(f"{q}_{n}", f"{q}{n}, мм (измерение {name})", "number")
        _add(f"{q}_dev_{n}", f"{q}{n} − ⟨{q}⟩, мм", "number")
        _add(f"{q}_sq_{n}", f"({q}{n} − ⟨{q}⟩)², мм²", "number")
    for key, label in SCALARS:
        _add(f"{q}_{key}", f"{name.capitalize()}: {label}", "number")

# 4-7 Плотность
for key, label in (("rho", "⟨ρ⟩, кг/м³"), ("gamma", "γ"), ("delta_rho", "Δρ, кг/м³"),
                   ("final_rho", "Окончательный результат: ρ"),
                   ("final_delta", "Окончательный результат: Δρ")):
    _add(key, label, "number")

# 8. Выводы
_add("conclusion", "Выводы", "text")