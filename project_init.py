import sqlite3
from datetime import datetime, timedelta


def setup_database():
    """Настройка базы данных для системы планирования"""
    db_connection = sqlite3.connect('planning_system.db')
    db_cursor = db_connection.cursor()

    print("🛠️ Подготовка базы данных...")

    # Таблица производственных мощностей
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Equipment (
        equipment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        equipment_name TEXT NOT NULL,
        is_active INTEGER DEFAULT 1,
        setup_date TEXT
    )
    ''')

    # Таблица категорий продукции
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Product_categories (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_title TEXT NOT NULL,
        parent_category INTEGER
    )
    ''')

    # Таблица изделий
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Manufactured_items (
        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_description TEXT NOT NULL,
        category_ref INTEGER,
        creation_date TEXT,
        FOREIGN KEY (category_ref) REFERENCES Product_categories(category_id)
    )
    ''')

    # Таблица контрагентов
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Contractors (
        contractor_id INTEGER PRIMARY KEY AUTOINCREMENT,
        contractor_name TEXT NOT NULL,
        registration_date TEXT
    )
    ''')

    # Таблица технологических процессов
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Production_processes (
        process_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_ref INTEGER,
        equipment_ref INTEGER,
        stage_number INTEGER,
        output_per_hour REAL,
        quality_factor REAL DEFAULT 1.0,
        creation_date TEXT,
        FOREIGN KEY (category_ref) REFERENCES Product_categories(category_id),
        FOREIGN KEY (equipment_ref) REFERENCES Equipment(equipment_id)
    )
    ''')

    # Таблица производственного календаря
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Schedule_calendar (
        schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
        scheduled_date TEXT NOT NULL,
        equipment_ref INTEGER,
        available_time REAL DEFAULT 23.0,
        FOREIGN KEY (equipment_ref) REFERENCES Equipment(equipment_id),
        UNIQUE(scheduled_date, equipment_ref)
    )
    ''')

    # Таблица клиентских заявок
    db_cursor.execute('''
    CREATE TABLE IF NOT EXISTS Client_orders (
        order_code TEXT PRIMARY KEY,
        contractor_ref INTEGER,
        item_ref INTEGER,
        required_amount REAL NOT NULL,
        allowed_deviation REAL,
        unit_mass REAL,
        completion_date TEXT NOT NULL,
        importance_level INTEGER,
        current_state INTEGER DEFAULT 1,
        FOREIGN KEY (contractor_ref) REFERENCES Contractors(contractor_id),
        FOREIGN KEY (item_ref) REFERENCES Manufactured_items(item_id)
    )
    ''')

    print("✅ Структура базы данных создана")

    # Заполнение справочников
    print("\n📥 Загрузка исходных данных...")

    # Производственное оборудование
    equipment_list = [
        ('Прокатный комплекс', 1, '2024-01-01'),
        ('Резочная машина №1', 1, '2024-01-01'),
        ('Упаковочная линия №1', 1, '2024-01-01'),
        ('Травильный аппарат', 1, '2024-01-01'),
        ('Дрессировочная линия', 1, '2024-01-01'),
        ('Резочная машина №2', 1, '2024-01-01'),
        ('Упаковочная линия №2', 1, '2024-01-01')
    ]
    db_cursor.executemany('INSERT INTO Equipment (equipment_name, is_active, setup_date) VALUES (?, ?, ?)',
                          equipment_list)

    # Категории продукции
    categories = [
        ('Лист горячекатаный', None),
        ('Лист г/к с травлением', 1),
        ('Рулон холоднокатаный', None),
        ('Рулон г/к травленый', None),
        ('Лист холоднокатаный', None),
        ('Рулон горячекатаный', None)
    ]
    db_cursor.executemany('INSERT INTO Product_categories (category_title, parent_category) VALUES (?, ?)', categories)

    # Номенклатура изделий
    items = [
        ('Лист г/к 12т', 1, '2024-01-01'),
        ('Лист г/к травл. 8т', 2, '2024-01-01'),
        ('Рулон х/к 14т', 3, '2024-01-01'),
        ('Лист г/к травл 6т', 2, '2024-01-01'),
        ('Рулон г/к травл-15т', 4, '2024-01-01'),
        ('Рулон х/к -1800-22т', 3, '2024-01-01'),
        ('Лист х/к 11т', 5, '2024-01-01'),
        ('Рулон г/к 15т', 6, '2024-01-01')
    ]
    db_cursor.executemany(
        'INSERT INTO Manufactured_items (item_description, category_ref, creation_date) VALUES (?, ?, ?)', items)

    # Контрагенты
    contractors = [
        ('Ростельмаш', '2024-01-01'),
        ('МетрПром', '2024-01-01'),
        ('Звезда', '2024-01-01'),
        ('Иркут', '2024-01-01'),
        ('СМ', '2024-01-01'),
        ('АвтоВАЗ', '2024-01-01'),
        ('SAIC Motor', '2024-01-01'),
        ('FAW Group', '2024-01-01')
    ]
    db_cursor.executemany('INSERT INTO Contractors (contractor_name, registration_date) VALUES (?, ?)', contractors)

    # Заказы клиентов
    client_orders = [
        ('SO1001', 1, 1, 1950, 15, 12, '2025-04-11', 1, 1),
        ('SO1002', 2, 2, 2500, 10, 8, '2025-04-18', 2, 1),
        ('SO1003', 3, 3, 1750, 15, 14, '2025-04-22', 2, 1),
        ('SO1004', 4, 4, 6150, 15, 6, '2025-04-30', 1, 1),
        ('SO1005', 5, 5, 1950, 15, 9, '2025-04-28', 3, 1),
        ('SO1006', 6, 6, 3120, 20, 14, '2025-04-10', 4, 1),
        ('SO1007', 7, 7, 1950, 15, 10, '2025-04-04', 3, 1),
        ('SO1008', 8, 8, 2180, 20, 18, '2025-04-12', 1, 1)
    ]
    db_cursor.executemany('''INSERT INTO Client_orders 
    (order_code, contractor_ref, item_ref, required_amount, allowed_deviation, unit_mass, completion_date, importance_level, current_state)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''', client_orders)

    # Технологические процессы
    processes = [
        # Группа 1
        (1, 1, 1, 155, 0.985, '2024-01-01'),
        (1, 2, 2, 190, 0.984, '2024-01-01'),
        (1, 3, 3, 180, 1.000, '2024-01-01'),

        # Группа 2
        (2, 1, 1, 155, 0.985, '2024-01-01'),
        (2, 4, 2, 160, 0.980, '2024-01-01'),
        (2, 2, 3, 190, 0.984, '2024-01-01'),
        (2, 3, 4, 180, 1.000, '2024-01-01'),

        # Группа 3
        (3, 1, 1, 155, 0.985, '2024-01-01'),
        (3, 5, 2, 150, 0.990, '2024-01-01'),
        (3, 6, 3, 150, 0.995, '2024-01-01'),
        (3, 7, 4, 200, 1.000, '2024-01-01'),

        # Группа 4
        (4, 1, 1, 155, 0.985, '2024-01-01'),
        (4, 4, 2, 160, 0.990, '2024-01-01'),
        (4, 2, 3, 190, 0.984, '2024-01-01'),
        (4, 3, 4, 180, 1.000, '2024-01-01'),

        # Группа 5
        (5, 1, 1, 155, 0.985, '2024-01-01'),
        (5, 5, 2, 150, 0.990, '2024-01-01'),
        (5, 2, 3, 190, 0.984, '2024-01-01'),
        (5, 3, 4, 180, 1.000, '2024-01-01'),

        # Группа 6
        (6, 1, 1, 155, 0.985, '2024-01-01'),
        (6, 2, 2, 190, 0.984, '2024-01-01'),
        (6, 3, 3, 180, 1.000, '2024-01-01'),
    ]

    db_cursor.executemany('''INSERT INTO Production_processes 
    (category_ref, equipment_ref, stage_number, output_per_hour, quality_factor, creation_date)
    VALUES (?, ?, ?, ?, ?, ?)''', processes)

    # Заполнение календаря на апрель 2025
    start_dt = datetime(2025, 4, 1)
    end_dt = datetime(2025, 4, 30)

    current_dt = start_dt
    while current_dt <= end_dt:
        date_str = current_dt.strftime('%Y-%m-%d')
        for eq_id in range(1, 8):
            db_cursor.execute('''
            INSERT OR IGNORE INTO Schedule_calendar (scheduled_date, equipment_ref, available_time)
            VALUES (?, ?, ?)
            ''', (date_str, eq_id, 23.0))
        current_dt += timedelta(days=1)

    db_connection.commit()

    print("✅ Исходные данные загружены")

    # Статистика
    print("\n📈 Общая статистика:")
    table_names = ['Equipment', 'Product_categories', 'Manufactured_items', 'Contractors',
                   'Client_orders', 'Production_processes', 'Schedule_calendar']

    for table in table_names:
        cnt = db_cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"   {table}: {cnt} зап.")

    print("\n📋 Пример клиентских заказов:")
    for row in db_cursor.execute(
            "SELECT order_code, contractor_ref, item_ref, required_amount, completion_date FROM Client_orders LIMIT 3"):
        print(f"   {row}")

    print("\n✅ База данных 'planning_system.db' готова к работе.")

    db_connection.close()


if __name__ == "__main__":
    setup_database()