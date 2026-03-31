import sqlite3
import csv
import os


def generate_csv_reports(db_file='planning_system.db'):
    """Формирование отчетов в CSV формате"""

    os.makedirs('Выгрузки', exist_ok=True)

    conn = sqlite3.connect(db_file)
    cur = conn.cursor()

    # Анализ по срокам выполнения
    cur.execute('''
    SELECT 
        completion_date,
        COUNT(*),
        SUM(required_amount),
        ROUND(AVG(required_amount), 1)
    FROM Client_orders
    GROUP BY completion_date
    ORDER BY completion_date
    ''')

    with open('Выгрузки/сроки_выполнения.csv', 'w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, delimiter=';')
        writer.writerow(['Плановая дата', 'Кол-во заказов', 'Суммарный вес', 'Средний вес'])
        writer.writerows(cur.fetchall())

    # Анализ по номенклатуре
    cur.execute('''
    SELECT 
        mi.item_description,
        COUNT(*),
        SUM(co.required_amount),
        ROUND(AVG(co.required_amount), 1),
        ROUND(SUM(co.required_amount) * 100.0 / (SELECT SUM(required_amount) FROM Client_orders), 1)
    FROM Client_orders co
    JOIN Manufactured_items mi ON co.item_ref = mi.item_id
    GROUP BY mi.item_description
    ORDER BY SUM(co.required_amount) DESC
    ''')

    with open('Выгрузки/номенклатура.csv', 'w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, delimiter=';')
        writer.writerow(['Изделие', 'Заказов', 'Общий вес', 'Средний вес', 'Доля %'])
        writer.writerows(cur.fetchall())

    # Анализ по контрагентам
    cur.execute('''
    SELECT 
        ctr.contractor_name,
        COUNT(*),
        SUM(ord.required_amount),
        ROUND(AVG(ord.required_amount), 1),
        ROUND(AVG(ord.importance_level), 1)
    FROM Client_orders ord
    JOIN Contractors ctr ON ord.contractor_ref = ctr.contractor_id
    GROUP BY ctr.contractor_name
    ORDER BY SUM(ord.required_amount) DESC
    ''')

    with open('Выгрузки/контрагенты.csv', 'w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, delimiter=';')
        writer.writerow(['Контрагент', 'Заказов', 'Общий вес', 'Средний вес', 'Ср. приоритет'])
        writer.writerows(cur.fetchall())

    conn.close()
    print("✅ CSV отчеты сформированы в папке 'Выгрузки'")


def generate_text_reports(db_file='planning_system.db'):
    """Формирование текстовых отчетов"""

    os.makedirs('Выгрузки', exist_ok=True)

    conn = sqlite3.connect(db_file)
    cur = conn.cursor()

    # Отчет по срокам
    with open('Выгрузки/сроки_выполнения.txt', 'w', encoding='utf-8') as file:
        file.write("АНАЛИТИКА: Сроки выполнения заказов\n")
        file.write("=" * 50 + "\n\n")

        cur.execute('''
        SELECT 
            completion_date,
            COUNT(*),
            SUM(required_amount),
            ROUND(AVG(required_amount), 1)
        FROM Client_orders
        GROUP BY completion_date
        ORDER BY completion_date
        ''')

        for record in cur.fetchall():
            file.write(f"📅 Дата: {record[0]}\n")
            file.write(f"   📦 Заказов: {record[1]}\n")
            file.write(f"   ⚖️  Вес: {record[2]:,.0f} т\n")
            file.write(f"   📊 В среднем: {record[3]} т\n")
            file.write("-" * 35 + "\n")

    # Отчет по продукции
    total_weight = cur.execute('SELECT SUM(required_amount) FROM Client_orders').fetchone()[0]

    with open('Выгрузки/номенклатура.txt', 'w', encoding='utf-8') as file:
        file.write("АНАЛИТИКА: Номенклатура продукции\n")
        file.write("=" * 50 + "\n")
        file.write(f"📈 Общий вес заказов: {total_weight:,.0f} тонн\n\n")

        cur.execute('''
        SELECT 
            mi.item_description,
            COUNT(*),
            SUM(co.required_amount),
            ROUND(AVG(co.required_amount), 1),
            ROUND(SUM(co.required_amount) * 100.0 / ?, 1)
        FROM Client_orders co
        JOIN Manufactured_items mi ON co.item_ref = mi.item_id
        GROUP BY mi.item_description
        ORDER BY SUM(co.required_amount) DESC
        ''', (total_weight,))

        for record in cur.fetchall():
            file.write(f"\n🏷️  Изделие: {record[0]}\n")
            file.write(f"   📦 Заказов: {record[1]}\n")
            file.write(f"   ⚖️  Вес: {record[2]:,.0f} т ({record[4]}% от общего)\n")
            file.write(f"   📊 Средний заказ: {record[3]} т\n")

    # Отчет по контрагентам
    with open('Выгрузки/контрагенты.txt', 'w', encoding='utf-8') as file:
        file.write("АНАЛИТИКА: Заказчики\n")
        file.write("=" * 50 + "\n\n")

        cur.execute('''
        SELECT 
            ctr.contractor_name,
            COUNT(*),
            SUM(ord.required_amount),
            ROUND(AVG(ord.required_amount), 1),
            ROUND(AVG(ord.importance_level), 1)
        FROM Client_orders ord
        JOIN Contractors ctr ON ord.contractor_ref = ctr.contractor_id
        GROUP BY ctr.contractor_name
        ORDER BY SUM(ord.required_amount) DESC
        ''')

        for record in cur.fetchall():
            file.write(f"🏢 Заказчик: {record[0]}\n")
            file.write(f"   📦 Заказов: {record[1]}\n")
            file.write(f"   ⚖️  Общий вес: {record[2]:,.0f} т\n")
            file.write(f"   📊 Средний вес: {record[3]} т\n")
            file.write(f"   ⭐ Приоритет: {record[4]}\n")
            file.write("-" * 35 + "\n")

    conn.close()
    print("✅ Текстовые отчеты сформированы в папке 'Выгрузки'")


if __name__ == "__main__":
    generate_csv_reports()
    generate_text_reports()