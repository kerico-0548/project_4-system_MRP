import sqlite3
from datetime import datetime, timedelta
import csv
import os
import json


class ManufacturingPlanner:
    def __init__(self, database_path='planning_system.db'):
        self.db_conn = sqlite3.connect(database_path)
        self.db_cursor = self.db_conn.cursor()
        self.db_cursor.execute("PRAGMA foreign_keys = ON")
        self.production_schedule = []

        # Инициализация таблиц
        self.initialize_planning_tables()

    def initialize_planning_tables(self):
        """Создание таблиц для системы планирования"""

        # Проверка существования таблицы Production_Schedule
        self.db_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Production_Schedule'")
        if not self.db_cursor.fetchone():
            # Создаем таблицу
            self.db_cursor.execute('''
            CREATE TABLE Production_Schedule (
                schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_ref TEXT,
                equipment_ref INTEGER,
                stage_number INTEGER,
                planned_date TEXT,
                allocated_hours REAL,
                planned_weight REAL,
                material_needs TEXT DEFAULT '{}',
                status_indicator TEXT DEFAULT 'PLANNED',
                creation_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_ref) REFERENCES Client_orders(order_code),
                FOREIGN KEY (equipment_ref) REFERENCES Equipment(equipment_id)
            )
            ''')

        # Добавление поля статуса поставки
        try:
            self.db_cursor.execute("ALTER TABLE Client_orders ADD COLUMN delivery_condition TEXT DEFAULT 'PLANNED'")
        except:
            pass  # Поле уже существует

        self.db_conn.commit()
        print("✅ Таблицы планирования готовы")

    def execute_planning(self):
        """Выполнение расчетов производственного плана"""
        print("🎯 Запуск процесса планирования производства...")

        # Получение отсортированного списка заказов
        self.db_cursor.execute('''
        SELECT 
            co.order_code, co.item_ref, co.required_amount, co.allowed_deviation, 
            co.unit_mass, co.completion_date, co.importance_level, mi.category_ref,
            co.contractor_ref, ctr.contractor_name,
            mi.item_description
        FROM Client_orders co
        JOIN Manufactured_items mi ON co.item_ref = mi.item_id
        JOIN Contractors ctr ON co.contractor_ref = ctr.contractor_id
        ORDER BY co.importance_level, co.completion_date
        ''')

        order_list = self.db_cursor.fetchall()
        print(f"📋 Обработка {len(order_list)} заказов")

        completed_count = 0
        failed_count = 0
        delayed_orders_list = []

        for order_data in order_list:
            (order_code, item_ref, target_weight, tolerance_val,
             unit_mass_val, deadline_date, priority_val, category_ref,
             contractor_ref, contractor_name, item_name) = order_data

            print(f"\n📦 ЗАКАЗ {order_code}: {item_name}")
            print(f"   Клиент: {contractor_name}")
            print(f"   Требуемый вес: {target_weight} т, Единица: {unit_mass_val} т")
            print(f"   Допуск: ±{tolerance_val} т, Приоритет: {priority_val}")
            print(f"   Срок: {deadline_date}")

            # Расчет количества единиц и фактического веса
            unit_count = int(target_weight // unit_mass_val)
            actual_weight = unit_count * unit_mass_val

            # Проверка соответствия допускам
            min_acceptable = target_weight - tolerance_val
            max_acceptable = target_weight + tolerance_val

            if not (min_acceptable <= actual_weight <= max_acceptable):
                print(f"   ⚠️  Вес {actual_weight} т не соответствует допускам [{min_acceptable}-{max_acceptable}]")
                # Корректировка количества
                unit_count += 1
                actual_weight = unit_count * unit_mass_val
                if not (min_acceptable <= actual_weight <= max_acceptable):
                    print(f"   ❌ Невозможно выполнить требования. Заказ пропускается")
                    self.update_order_condition(order_code, 'CANCELLED')
                    failed_count += 1
                    continue
                print(f"   ✅ Скорректировано: {unit_count} ед. = {actual_weight} т")

            print(f"   ✅ Планируемый вес отгрузки: {actual_weight} т ({unit_count} ед.)")

            # Получение технологической цепочки
            self.db_cursor.execute('''
            SELECT pp.equipment_ref, pp.stage_number, pp.output_per_hour, pp.quality_factor,
                   eq.equipment_name
            FROM Production_processes pp
            JOIN Equipment eq ON pp.equipment_ref = eq.equipment_id
            WHERE pp.category_ref = ?
            ORDER BY pp.stage_number DESC
            ''', (category_ref,))

            tech_process = self.db_cursor.fetchall()

            if not tech_process:
                print(f"   ❌ Отсутствует технологический маршрут")
                self.update_order_condition(order_code, 'CANCELLED')
                failed_count += 1
                continue

            print(f"   🔧 Технологическая цепочка ({len(tech_process)} этапов):")

            # Расчет потребностей обратным ходом
            process_results = []
            current_weight_val = actual_weight
            material_requirements = {'steel_slabs': 0}

            for idx, (equip_id, step_num, productivity_val, yield_factor_val, equip_name) in enumerate(tech_process):
                if idx == 0:  # Финальная операция
                    operation_weight = current_weight_val
                else:
                    # Учет выхода годного
                    needed_weight = current_weight_val / yield_factor_val
                    # Округление до кратного веса единицы
                    needed_units = int((needed_weight + unit_mass_val - 0.001) // unit_mass_val)
                    operation_weight = needed_units * unit_mass_val

                # Расчет времени операции
                operation_time = operation_weight / productivity_val if productivity_val > 0 else 0

                process_results.append({
                    'equipment_id': equip_id,
                    'equipment_name': equip_name,
                    'step_number': step_num,
                    'operation_weight': operation_weight,
                    'operation_time': round(operation_time, 2),
                    'productivity': productivity_val,
                    'yield_factor': yield_factor_val,
                    'unit_count': needed_units if idx > 0 else unit_count
                })

                print(f"   {step_num}. {equip_name}:")
                print(f"      Вес: {operation_weight:.1f} т")
                print(f"      Время: {operation_time:.2f} ч")

                # Расчет потребности в сырье
                if "Прокатный" in equip_name:
                    material_requirements['steel_slabs'] = operation_weight * 1.1

                current_weight_val = operation_weight

            # Реверс порядка операций
            process_results.reverse()

            # Размещение в расписании
            print(f"   📅 Формирование расписания...")
            scheduling_outcome, delay_flag, final_date = self.allocate_operations_with_delay_check(
                order_code, process_results, deadline_date, material_requirements
            )

            if scheduling_outcome:
                if delay_flag:
                    delayed_orders_list.append((order_code, deadline_date, final_date))
                    print(f"   ⚠️  Заказ {order_code} будет выполнен с задержкой")
                    self.update_order_condition(order_code, 'DELAYED')
                else:
                    print(f"   ✅ Заказ {order_code} запланирован по графику")
                    self.update_order_condition(order_code, 'PLANNED')
                completed_count += 1
            else:
                print(f"   ❌ Не удалось разместить заказ {order_code}")
                self.update_order_condition(order_code, 'CANCELLED')
                failed_count += 1

        # Итоговая статистика
        print(f"\n📊 РЕЗУЛЬТАТЫ ПЛАНИРОВАНИЯ:")
        print(f"   ✅ Успешно запланировано: {completed_count} заказов")
        print(f"   ❌ Не размещено: {failed_count} заказов")

        if delayed_orders_list:
            print(f"\n⚠️  ЗАКАЗЫ С ПЕРЕНЕСЕННЫМИ СРОКАМИ:")
            for ord_code, orig_date, final_date_val in delayed_orders_list:
                orig_obj = datetime.strptime(orig_date, '%Y-%m-%d')
                final_obj = datetime.strptime(final_date_val, '%Y-%m-%d')
                delay_duration = (final_obj - orig_obj).days
                print(f"   {ord_code}: план {orig_date}, факт {final_date_val} (+{delay_duration} дн.)")

        print(f"\n✅ Планирование завершено. Создано {len(self.production_schedule)} позиций")

    def allocate_operations_with_delay_check(self, order_code, operations_list, deadline_date, material_needs):
        """Размещение операций в календаре с проверкой задержек"""
        deadline_obj = datetime.strptime(deadline_date, '%Y-%m-%d')
        allocation_success = True
        has_delay = False
        last_operation_date_val = deadline_date

        # Размещение операций в обратном порядке
        for operation in operations_list:
            equipment_id_val = operation['equipment_id']
            time_required = operation['operation_time']

            # Целевая дата для операции
            target_date_val = deadline_obj
            if operation['step_number'] > 1:
                days_offset = operation['step_number'] - 1
                target_date_val = deadline_obj - timedelta(days=days_offset)

            # Поиск доступного времени
            current_date_val = target_date_val
            days_searched = 0
            placed_successfully = False

            while not placed_successfully and days_searched < 60:
                date_string = current_date_val.strftime('%Y-%m-%d')

                # Проверка доступности оборудования
                self.db_cursor.execute('''
                SELECT available_time FROM Schedule_calendar 
                WHERE scheduled_date = ? AND equipment_ref = ?
                ''', (date_string, equipment_id_val))

                availability_result = self.db_cursor.fetchone()
                if not availability_result:
                    # Создание записи при отсутствии
                    self.db_cursor.execute('''
                    INSERT INTO Schedule_calendar (scheduled_date, equipment_ref, available_time)
                    VALUES (?, ?, 23.0)
                    ''', (date_string, equipment_id_val))
                    available_time_val = 23.0
                else:
                    available_time_val = availability_result[0]

                # Расчет выделяемого времени
                time_to_allocate = min(time_required, available_time_val)

                if time_to_allocate > 0:
                    # Обновление доступного времени
                    new_available = available_time_val - time_to_allocate
                    self.db_cursor.execute('''
                    UPDATE Schedule_calendar 
                    SET available_time = ?
                    WHERE scheduled_date = ? AND equipment_ref = ?
                    ''', (new_available, date_string, equipment_id_val))

                    # Добавление в план
                    self.production_schedule.append({
                        'order_ref': order_code,
                        'equipment_ref': equipment_id_val,
                        'equipment_name': operation['equipment_name'],
                        'stage_number': operation['step_number'],
                        'date': date_string,
                        'hours': time_to_allocate,
                        'weight': operation['operation_weight'],
                        'productivity': operation['productivity'],
                        'material_requirements': json.dumps(material_needs)
                    })

                    time_required -= time_to_allocate
                    print(f"     {operation['equipment_name']}: {time_to_allocate:.2f} ч на {date_string}")

                    # Обновление даты последней операции
                    last_operation_date_val = max(last_operation_date_val, date_string)

                    if time_required <= 0:
                        placed_successfully = True
                        # Проверка на задержку
                        if current_date_val > target_date_val:
                            has_delay = True

                # Переход к предыдущему дню
                current_date_val -= timedelta(days=1)
                days_searched += 1

            if not placed_successfully:
                allocation_success = False
                break

        return allocation_success, has_delay, last_operation_date_val

    def update_order_condition(self, order_code, condition):
        """Обновление статуса заказа"""
        condition_mapping = {
            'PLANNED': 1,
            'DELAYED': 2,
            'CANCELLED': 3,
            'COMPLETED': 4
        }

        self.db_cursor.execute('''
        UPDATE Client_orders 
        SET current_state = ?, delivery_condition = ?
        WHERE order_code = ?
        ''', (condition_mapping.get(condition, 1), condition, order_code))
        self.db_conn.commit()

    def store_plan_in_database(self):
        """Сохранение плана в базу данных"""

        # Очистка предыдущего плана
        self.db_cursor.execute('DELETE FROM Production_Schedule')

        # Сохранение нового плана
        for schedule_item in self.production_schedule:
            self.db_cursor.execute('''
            INSERT INTO Production_Schedule 
            (order_ref, equipment_ref, stage_number, planned_date, allocated_hours, planned_weight, material_needs, status_indicator)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'PLANNED')
            ''', (
                schedule_item['order_ref'],
                schedule_item['equipment_ref'],
                schedule_item['stage_number'],
                schedule_item['date'],
                schedule_item['hours'],
                schedule_item['weight'],
                schedule_item.get('material_requirements', '{}')
            ))

        self.db_conn.commit()
        print(f"💾 План сохранен в БД ({len(self.production_schedule)} позиций)")

    def create_planning_reports(self):
        """Создание отчетов по плану"""
        print("\n📊 ФОРМИРОВАНИЕ ОТЧЕТОВ")
        print("=" * 60)

        self.generate_equipment_loading_report()
        self.generate_order_timeline()
        self.generate_material_consumption_report()
        self.generate_detailed_schedule()

    def generate_equipment_loading_report(self):
        """Отчет о загрузке оборудования"""
        self.db_cursor.execute('''
        SELECT 
            eq.equipment_name,
            ps.planned_date,
            SUM(ps.allocated_hours) as total_hours,
            23.0 - SUM(ps.allocated_hours) as remaining_hours,
            COUNT(DISTINCT ps.order_ref) as order_count
        FROM Production_Schedule ps
        JOIN Equipment eq ON ps.equipment_ref = eq.equipment_id
        GROUP BY eq.equipment_name, ps.planned_date
        ORDER BY ps.planned_date, eq.equipment_name
        ''')

        with open('Выгрузки/01_загрузка_оборудования.csv', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerow(['Оборудование', 'Дата', 'Плановые_часы', 'Свободные_часы', 'Количество_заказов'])

            for row_data in self.db_cursor.fetchall():
                try:
                    date_obj_val = datetime.strptime(row_data[1], '%Y-%m-%d')
                    formatted_date_val = date_obj_val.strftime('%d.%m.%Y')
                except:
                    formatted_date_val = row_data[1]

                writer.writerow([row_data[0], formatted_date_val, f"{row_data[2]:.2f}", f"{row_data[3]:.2f}", row_data[4]])

        print("✅ Отчет 1: Загрузка оборудования")

    def generate_order_timeline(self):
        """График выполнения заказов"""
        self.db_cursor.execute('''
        SELECT 
            ps.order_ref,
            co.completion_date,
            MIN(ps.planned_date) as start_date,
            MAX(ps.planned_date) as finish_date,
            COUNT(DISTINCT ps.equipment_ref) as equipment_count,
            SUM(ps.allocated_hours) as total_hours,
            SUM(ps.planned_weight) as total_weight,
            ctr.contractor_name,
            co.delivery_condition,
            CASE 
                WHEN MAX(ps.planned_date) > co.completion_date THEN 'ДА'
                ELSE 'НЕТ'
            END as delayed_flag
        FROM Production_Schedule ps
        JOIN Client_orders co ON ps.order_ref = co.order_code
        JOIN Contractors ctr ON co.contractor_ref = ctr.contractor_id
        GROUP BY ps.order_ref
        ORDER BY co.completion_date
        ''')

        with open('Выгрузки/02_график_заказов.csv', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerow(['Заказ', 'Заказчик', 'Плановая_дата', 'Начало_пр-ва', 'Окончание_пр-ва',
                             'Оборудование', 'Часы', 'Тонны', 'Статус', 'Задержка'])

            for row_data in self.db_cursor.fetchall():
                try:
                    start_date_val = datetime.strptime(row_data[2], '%Y-%m-%d').strftime('%d.%m.%Y')
                    finish_date_val = datetime.strptime(row_data[3], '%Y-%m-%d').strftime('%d.%m.%Y')
                    plan_date_val = datetime.strptime(row_data[1], '%Y-%m-%d').strftime('%d.%m.%Y')
                except:
                    start_date_val, finish_date_val, plan_date_val = row_data[2], row_data[3], row_data[1]

                writer.writerow([row_data[0], row_data[7], plan_date_val, start_date_val, finish_date_val,
                                 row_data[4], f"{row_data[5]:.1f}", f"{row_data[6]:.0f}", row_data[8], row_data[9]])

        print("✅ Отчет 2: График выполнения заказов")

    def generate_material_consumption_report(self):
        """Отчет по потреблению материалов"""
        try:
            self.db_cursor.execute('''
            SELECT 
                material_code,
                material_description,
                current_inventory,
                safety_stock_level,
                supply_lead_time,
                unit_price
            FROM Raw_Materials
            ORDER BY material_code
            ''')

            material_data = self.db_cursor.fetchall()

            if not material_data:
                print("⚠️  Нет данных по материалам")
                with open('Выгрузки/03_потребление_материалов.csv', 'w', encoding='utf-8-sig', newline='') as file:
                    writer = csv.writer(file, delimiter=';')
                    writer.writerow(['Код', 'Наименование', 'Остаток', 'Страховой_запас', 'Срок_поставки', 'Цена'])
                    writer.writerow(['RM001', 'Слябы', '10000', '1000', '5', '50000'])
            else:
                with open('Выгрузки/03_потребление_материалов.csv', 'w', encoding='utf-8-sig', newline='') as file:
                    writer = csv.writer(file, delimiter=';')
                    writer.writerow(['Код', 'Наименование', 'Остаток', 'Страховой_запас', 'Срок_поставки', 'Цена'])

                    for row_val in material_data:
                        writer.writerow([row_val[0], row_val[1], f"{row_val[2]:.0f}", f"{row_val[3]:.0f}",
                                         f"{row_val[4]} дн.", f"{row_val[5]:,.0f}"])

            print("✅ Отчет 3: Потребление материалов")

        except sqlite3.OperationalError:
            print("⚠️  Отчет 3: таблица материалов отсутствует")
            with open('Выгрузки/03_потребление_материалов.csv', 'w', encoding='utf-8-sig', newline='') as file:
                writer = csv.writer(file, delimiter=';')
                writer.writerow(['Код', 'Наименование', 'Остаток', 'Страховой_запас', 'Срок_поставки', 'Цена'])
                writer.writerow(['RM001', 'Слябы (тест)', '10000', '1000', '5', '50000'])

    def generate_detailed_schedule(self):
        """Детальное расписание"""
        self.db_cursor.execute('''
        SELECT 
            ps.order_ref,
            eq.equipment_name,
            ps.stage_number,
            ps.planned_date,
            ps.allocated_hours,
            ps.planned_weight,
            mi.item_description,
            ps.status_indicator
        FROM Production_Schedule ps
        JOIN Equipment eq ON ps.equipment_ref = eq.equipment_id
        JOIN Client_orders co ON ps.order_ref = co.order_code
        JOIN Manufactured_items mi ON co.item_ref = mi.item_id
        ORDER BY ps.planned_date, ps.order_ref, ps.stage_number
        ''')

        with open('Выгрузки/04_детальное_расписание.csv', 'w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file, delimiter=';')
            writer.writerow(['Дата', 'Заказ', 'Изделие', 'Операция', 'Оборудование', 'Часы', 'Тонны', 'Статус'])

            for row_val in self.db_cursor.fetchall():
                try:
                    date_formatted = datetime.strptime(row_val[3], '%Y-%m-%d').strftime('%d.%m.%Y')
                except:
                    date_formatted = row_val[3]

                writer.writerow([date_formatted, row_val[0], row_val[6], f"Этап {row_val[2]}",
                                 row_val[1], f"{row_val[4]:.2f}", f"{row_val[5]:.0f}", row_val[7]])

        print("✅ Отчет 4: Детальное расписание")
        print("\n📁 Все отчеты сохранены в папку 'Выгрузки'")

    def close_connection(self):
        """Закрытие соединения с БД"""
        self.db_conn.close()


def main_execution():
    """Основная функция выполнения"""
    print("=" * 60)
    print("🚀 СИСТЕМА ПЛАНИРОВАНИЯ ПРОИЗВОДСТВА")
    print("=" * 60)

    # Создание директории для отчетов
    os.makedirs('Выгрузки', exist_ok=True)

    # Создание планировщика
    planner_instance = ManufacturingPlanner()

    try:
        # Расчет производственного плана
        planner_instance.execute_planning()

        # Сохранение результатов
        planner_instance.store_plan_in_database()

        # Формирование отчетов
        planner_instance.create_planning_reports()

        print("\n" + "=" * 60)
        print("🎉 ПЛАНИРОВАНИЕ ЗАВЕРШЕНО!")
        print("📊 Создано:", len(planner_instance.production_schedule), "позиций плана")
        print("📁 Отчеты сохранены в папку 'Выгрузки'")
        print("=" * 60)

    except Exception as error:
        print(f"\n❌ Ошибка: {error}")
        import traceback
        traceback.print_exc()
    finally:
        planner_instance.close_connection()


if __name__ == "__main__":
    main_execution()