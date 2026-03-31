import sqlite3
from datetime import datetime, timedelta
import csv
import os


class MRPCalculator:
    def __init__(self, db_path='planning_system.db'):
        self.db_conn = sqlite3.connect(db_path)
        self.db_cursor = self.db_conn.cursor()
        self.db_cursor.execute("PRAGMA foreign_keys = ON")

    def setup_mrp_table(self):
        """Создание таблицы для плана MRP"""
        self.db_cursor.execute('''
        CREATE TABLE IF NOT EXISTS MRP_Plan (
            record_id INTEGER PRIMARY KEY AUTOINCREMENT,
            material_id VARCHAR(20),
            material_description TEXT,
            required_qty REAL,
            required_mass REAL,
            need_date TEXT,
            order_ref TEXT,
            operation_no INTEGER,
            current_status TEXT DEFAULT 'PLANNED',
            entry_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_ref) REFERENCES Client_orders(order_code)
        )
        ''')

        print("✅ Таблица MRP_Plan создана")

    def perform_mrp_calculation(self):
        """Выполнение расчетов потребности в материалах"""
        print("\n📊 Расчет потребности в материалах (MRP)...")

        # Очистка предыдущих данных
        self.db_cursor.execute('DELETE FROM MRP_Plan')

        # Получение данных из плана производства
        self.db_cursor.execute('''
        SELECT 
            ps.order_ref,
            ps.stage_number,
            ps.planned_date,
            ps.planned_weight,
            eq.equipment_name,
            co.item_ref,
            mi.item_description,
            mi.category_ref,
            pc.category_title
        FROM Production_Schedule ps
        JOIN Equipment eq ON ps.equipment_ref = eq.equipment_id
        JOIN Client_orders co ON ps.order_ref = co.order_code
        JOIN Manufactured_items mi ON co.item_ref = mi.item_id
        JOIN Product_categories pc ON mi.category_ref = pc.category_id
        ORDER BY ps.planned_date, ps.order_ref, ps.stage_number
        ''')

        production_data = self.db_cursor.fetchall()

        if not production_data:
            print("⚠️  Отсутствуют данные плана производства")
            return

        print(f"📋 Анализ {len(production_data)} производственных операций...")

        # Обработка каждой операции
        for record in production_data:
            (order_ref_val, step_no, plan_date_val, weight_val,
             equipment_name_val, item_ref_val, item_desc,
             category_ref_val, category_name) = record

            # Определение типа материала
            material_type = self.identify_material_type(equipment_name_val, category_name, step_no)
            material_code = self.generate_material_code(material_type)

            if material_code:
                # Расчет количества единиц
                unit_mass = self.get_unit_mass_for_item(item_ref_val)
                if unit_mass and unit_mass > 0:
                    quantity_val = weight_val / unit_mass
                else:
                    quantity_val = 0

                # Добавление записи в MRP план
                self.db_cursor.execute('''
                INSERT INTO MRP_Plan 
                (material_id, material_description, required_qty, required_mass, 
                 need_date, order_ref, operation_no, current_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'PLANNED')
                ''', (
                    material_code,
                    material_type,
                    round(quantity_val, 1),
                    round(weight_val, 1),
                    plan_date_val,
                    order_ref_val,
                    step_no
                ))

        self.db_conn.commit()
        print(f"✅ MRP план рассчитан: {len(production_data)} записей")

    def identify_material_type(self, equipment_name, category_name, step_number):
        """Идентификация типа материала"""

        if "Прокатный" in equipment_name:
            if "г/к" in category_name and "травл" in category_name:
                return "Рулон г/к с травлением"
            elif "г/к" in category_name:
                return "Рулон горячекатаный"
            elif "х/к" in category_name:
                return "Рулон холоднокатаный"
            elif "лист" in category_name.lower() and "травл" in category_name:
                return "Лист г/к травленый"
            elif "лист" in category_name.lower():
                return "Лист горячекатаный"

        elif "травления" in equipment_name:
            return f"Материал после травления ({category_name})"

        elif "дрессировки" in equipment_name:
            return f"Рулон х/к после дрессировки"

        elif "резки" in equipment_name:
            if "упак" in equipment_name.lower() or step_number >= 3:
                return f"Готовая продукция ({category_name})"
            else:
                return f"Материал после резки ({category_name})"

        elif "упаковки" in equipment_name:
            return f"Готовая упакованная продукция ({category_name})"

        return f"Промежуточный материал ({category_name})"

    def generate_material_code(self, material_type):
        """Генерация кода материала"""
        code_mapping = {
            "Рулон горячекатаный": "RGK001",
            "Рулон г/к с травлением": "RGKT001",
            "Рулон холоднокатаный": "RXK001",
            "Лист горячекатаный": "LGK001",
            "Лист г/к травленый": "LGKT001",
            "Слябы": "SLAB001"
        }
        return code_mapping.get(material_type, f"MAT{abs(hash(material_type)) % 10000:04d}")

    def get_unit_mass_for_item(self, item_id):
        """Получение массы единицы изделия"""
        self.db_cursor.execute('SELECT unit_mass FROM Client_orders WHERE item_ref = ?', (item_id,))
        result = self.db_cursor.fetchone()
        if result:
            return result[0]

        self.db_cursor.execute('SELECT item_description FROM Manufactured_items WHERE item_id = ?', (item_id,))
        result = self.db_cursor.fetchone()
        if result:
            desc_text = result[0]
            import re
            numbers_found = re.findall(r'\d+', desc_text)
            if numbers_found:
                return float(numbers_found[0])

        return 12.0

    def generate_daily_mrp_report(self):
        """Формирование ежедневного отчета MRP"""
        print("\n📈 Формирование ежедневного отчета MRP...")

        # Получение диапазона дат
        self.db_cursor.execute('SELECT MIN(planned_date), MAX(planned_date) FROM Production_Schedule')
        min_date_val, max_date_val = self.db_cursor.fetchone()

        if not min_date_val or not max_date_val:
            print("⚠️  Нет данных для отчета")
            return

        # Создание списка дат
        start_dt = datetime.strptime(min_date_val, '%Y-%m-%d')
        end_dt = datetime.strptime(max_date_val, '%Y-%m-%d')

        date_list = []
        current_dt = start_dt
        while current_dt <= end_dt:
            date_list.append(current_dt.strftime('%d.%m.%Y'))
            current_dt += timedelta(days=1)

        # Группировка данных
        self.db_cursor.execute('''
        SELECT 
            material_description,
            need_date,
            SUM(required_mass) as total_mass,
            SUM(required_qty) as total_qty
        FROM MRP_Plan
        GROUP BY material_description, need_date
        ORDER BY material_description, need_date
        ''')

        mrp_dataset = self.db_cursor.fetchall()

        # Структурирование данных
        materials_dict = {}
        for mat_desc, need_dt, mass_val, qty_val in mrp_dataset:
            if mat_desc not in materials_dict:
                materials_dict[mat_desc] = {'mass': {}, 'quantity': {}}

            try:
                dt_obj = datetime.strptime(need_dt, '%Y-%m-%d')
                formatted_dt = dt_obj.strftime('%d.%m.%Y')
            except:
                formatted_dt = need_dt

            materials_dict[mat_desc]['mass'][formatted_dt] = mass_val
            materials_dict[mat_desc]['quantity'][formatted_dt] = qty_val

        # 1. Отчет по массе
        self.create_mass_report(materials_dict, date_list, '05_mrp_отчет_по_массе.csv')

        # 2. Отчет по количеству
        self.create_quantity_report(materials_dict, date_list, '06_mrp_отчет_по_количеству.csv')

        # 3. Детальный отчет
        self.create_detailed_mrp_report()

        print("✅ Отчеты MRP созданы")

    def create_mass_report(self, materials_data, dates, filename):
        """Создание отчета по массе"""
        with open(f'Выгрузки/{filename}', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            header_row = ['Материал'] + dates
            writer.writerow(header_row)

            for mat_name in sorted(materials_data.keys()):
                data_row = [mat_name]
                for date_val in dates:
                    mass_value = materials_data[mat_name]['mass'].get(date_val, 0)
                    data_row.append(f"{mass_value:.0f}" if mass_value > 0 else "")
                writer.writerow(data_row)

    def create_quantity_report(self, materials_data, dates, filename):
        """Создание отчета по количеству"""
        with open(f'Выгрузки/{filename}', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            header_row = ['Материал'] + dates
            writer.writerow(header_row)

            for mat_name in sorted(materials_data.keys()):
                data_row = [mat_name]
                for date_val in dates:
                    qty_value = materials_data[mat_name]['quantity'].get(date_val, 0)
                    data_row.append(f"{qty_value:.0f}" if qty_value > 0 else "")
                writer.writerow(data_row)

    def create_detailed_mrp_report(self):
        """Создание детального отчета MRP"""
        self.db_cursor.execute('''
        SELECT 
            mp.material_id,
            mp.material_description,
            mp.required_qty,
            mp.required_mass,
            mp.need_date,
            mp.order_ref,
            mi.item_description,
            ctr.contractor_name,
            mp.current_status
        FROM MRP_Plan mp
        LEFT JOIN Client_orders co ON mp.order_ref = co.order_code
        LEFT JOIN Manufactured_items mi ON co.item_ref = mi.item_id
        LEFT JOIN Contractors ctr ON co.contractor_ref = ctr.contractor_id
        ORDER BY mp.need_date, mp.material_description, mp.order_ref
        ''')

        with open('Выгрузки/07_mrp_детальный_отчет.csv', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerow(['Код_материала', 'Материал', 'Кол-во_шт', 'Вес_т', 'Дата_требования',
                             'Заказ', 'Изделие', 'Заказчик', 'Статус'])

            for row_val in self.db_cursor.fetchall():
                writer.writerow([row_val[0], row_val[1], f"{row_val[2]:.1f}", f"{row_val[3]:.1f}",
                                 row_val[4], row_val[5], row_val[6], row_val[7], row_val[8]])

    def create_sql_mrp_reports(self):
        """Создание SQL отчетов"""
        print("\n🗄️  Формирование SQL отчетов...")

        # Отчет по месяцам
        self.db_cursor.execute('''
        SELECT 
            strftime('%Y-%m', need_date) as period_month,
            material_description,
            SUM(required_mass) as total_mass,
            SUM(required_qty) as total_qty,
            COUNT(DISTINCT order_ref) as order_count
        FROM MRP_Plan
        GROUP BY strftime('%Y-%m', need_date), material_description
        ORDER BY period_month, total_mass DESC
        ''')

        with open('Выгрузки/08_sql_отчет_по_месяцам.csv', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerow(['Месяц', 'Материал', 'Общий_вес_т', 'Общее_кол-во_шт', 'Заказов'])

            for row_val in self.db_cursor.fetchall():
                writer.writerow([row_val[0], row_val[1], f"{row_val[2]:.0f}", f"{row_val[3]:.0f}", row_val[4]])

        # Топ материалов
        self.db_cursor.execute('''
        SELECT 
            material_description,
            SUM(required_mass) as total_mass,
            SUM(required_qty) as total_qty,
            COUNT(*) as requirement_count
        FROM MRP_Plan
        GROUP BY material_description
        ORDER BY total_mass DESC
        LIMIT 10
        ''')

        with open('Выгрузки/09_sql_топ_материалов.csv', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerow(['Материал', 'Общий_вес_т', 'Общее_кол-во_шт', 'Кол-во_требований'])

            for row_val in self.db_cursor.fetchall():
                writer.writerow([row_val[0], f"{row_val[1]:.0f}", f"{row_val[2]:.0f}", row_val[3]])

        print("✅ SQL отчеты созданы")

    def show_mrp_summary(self):
        """Отображение сводки по MRP"""
        print("\n📊 СВОДКА MRP ПЛАНА:")
        print("=" * 60)

        # Общая статистика
        self.db_cursor.execute('SELECT COUNT(*) FROM MRP_Plan')
        total_count = self.db_cursor.fetchone()[0]

        self.db_cursor.execute('SELECT COUNT(DISTINCT material_description) FROM MRP_Plan')
        unique_materials = self.db_cursor.fetchone()[0]

        self.db_cursor.execute('SELECT SUM(required_mass) FROM MRP_Plan')
        total_mass = self.db_cursor.fetchone()[0] or 0

        self.db_cursor.execute('SELECT MIN(need_date), MAX(need_date) FROM MRP_Plan')
        date_interval = self.db_cursor.fetchone()

        print(f"📈 Всего записей: {total_count}")
        print(f"🏷️  Уникальных материалов: {unique_materials}")
        print(f"⚖️  Общая масса: {total_mass:,.0f} т")

        if date_interval[0] and date_interval[1]:
            print(f"📅 Плановый период: {date_interval[0]} - {date_interval[1]}")

        # Топ материалов
        print("\n🏆 ТОП-5 материалов по массе:")
        self.db_cursor.execute('''
        SELECT material_description, SUM(required_mass) as material_mass
        FROM MRP_Plan 
        GROUP BY material_description 
        ORDER BY material_mass DESC 
        LIMIT 5
        ''')

        for idx, (material_name, mass_value) in enumerate(self.db_cursor.fetchall(), 1):
            print(f"  {idx}. {material_name}: {mass_value:,.0f} т")

    def close_db(self):
        """Закрытие соединения с БД"""
        self.db_conn.close()


def main():
    """Основная функция MRP калькулятора"""
    print("=" * 60)
    print("📦 МОДУЛЬ РАСЧЕТА ПОТРЕБНОСТИ В МАТЕРИАЛАХ (MRP)")
    print("=" * 60)

    # Создание директории
    os.makedirs('Выгрузки', exist_ok=True)

    # Создание калькулятора
    mrp_calc = MRPCalculator()

    try:
        # 1. Создание таблицы
        mrp_calc.setup_mrp_table()

        # 2. Расчет плана
        mrp_calc.perform_mrp_calculation()

        # 3. Формирование отчетов
        mrp_calc.generate_daily_mrp_report()
        mrp_calc.create_sql_mrp_reports()

        # 4. Сводка
        mrp_calc.show_mrp_summary()

        print("\n" + "=" * 60)
        print("✅ MRP РАСЧЕТ ВЫПОЛНЕН! СОЗДАНО:")
        print("   1. Таблица MRP_Plan")
        print("   2. Отчеты в папке 'Выгрузки':")
        print("      - 05_mrp_отчет_по_массе.csv")
        print("      - 06_mrp_отчет_по_количеству.csv")
        print("      - 07_mrp_детальный_отчет.csv")
        print("      - 08_sql_отчет_по_месяцам.csv")
        print("      - 09_sql_топ_материалов.csv")
        print("=" * 60)

    except Exception as err:
        print(f"\n❌ Ошибка: {err}")
        import traceback
        traceback.print_exc()
    finally:
        mrp_calc.close_db()


if __name__ == "__main__":
    main()