import subprocess
import os
import sys


def display_menu():
    """Отображение меню приложения"""
    print("\n" + "=" * 60)
    print("🏭 СИСТЕМА ПЛАНИРОВАНИЯ ПРОИЗВОДСТВА")
    print("=" * 60)
    print("\nВыберите действие:")
    print("1. 🛠️  Инициализация базы данных")
    print("2. 📊 Формирование аналитических отчетов")
    print("3. 📅 Расчет производственного плана")
    print("4. 📦 Расчет потребности в материалах (MRP)")
    print("5. 🔄 Выполнить все этапы последовательно")
    print("6. 🚪 Выход")
    print("-" * 60)


def run_module(module_name):
    """Запуск Python модуля"""
    try:
        result = subprocess.run([sys.executable, module_name],
                                capture_output=True, text=True, encoding='utf-8')
        print("\n" + "=" * 40)
        print(f"РЕЗУЛЬТАТ ВЫПОЛНЕНИЯ {module_name}:")
        print("=" * 40)
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print("ОШИБКИ:")
            print(result.stderr)
        return True
    except Exception as e:
        print(f"❌ Ошибка при запуске {module_name}: {e}")
        return False


def execute_all_steps():
    """Последовательное выполнение всех этапов"""
    print("\n🔄 Запуск полного цикла планирования...")

    steps = [
        ("🛠️  Инициализация БД", "project_init.py"),
        ("📊 Формирование отчетов", "data_reports.py"),
        ("📅 Расчет производственного плана", "plan_builder.py"),
        ("📦 Расчет MRP", "mrp_calculator.py")
    ]

    for step_name, module_file in steps:
        print(f"\n▶️  Выполнение: {step_name}")
        if os.path.exists(module_file):
            success = run_module(module_file)
            if not success:
                print(f"❌ Прервано на этапе: {step_name}")
                return False
        else:
            print(f"⚠️  Файл {module_file} не найден")

    print("\n✅ Все этапы успешно выполнены!")
    return True


def main():
    """Основная функция приложения"""
    while True:
        display_menu()

        try:
            choice = input("\nВведите номер действия (1-6): ").strip()

            if choice == '1':
                print("\n🛠️  Запуск инициализации базы данных...")
                run_module("project_init.py")

            elif choice == '2':
                print("\n📊 Запуск формирования отчетов...")
                run_module("data_reports.py")

            elif choice == '3':
                print("\n📅 Запуск расчета производственного плана...")
                run_module("plan_builder.py")

            elif choice == '4':
                print("\n📦 Запуск расчета MRP...")
                if os.path.exists("mrp_calculator.py"):
                    run_module("mrp_calculator.py")
                else:
                    print("⚠️  Файл mrp_calculator.py не найден")
                    print("Сначала выполните расчет производственного плана (пункт 3)")

            elif choice == '5':
                confirm = input("\n⚠️  Это выполнит все этапы последовательно. Продолжить? (да/нет): ")
                if confirm.lower() in ['да', 'д', 'y', 'yes']:
                    execute_all_steps()
                else:
                    print("❌ Отменено")

            elif choice == '6':
                print("\n👋 Завершение работы...")
                break

            else:
                print("❌ Неверный выбор. Попробуйте снова.")

            input("\nНажмите Enter для продолжения...")

        except KeyboardInterrupt:
            print("\n\n👋 Прервано пользователем")
            break
        except Exception as e:
            print(f"\n❌ Ошибка: {e}")


if __name__ == "__main__":
    # Проверка наличия необходимых файлов
    required_files = ['project_init.py', 'data_reports.py', 'plan_builder.py']
    missing_files = [f for f in required_files if not os.path.exists(f)]

    if missing_files:
        print("⚠️  Внимание! Отсутствуют необходимые файлы:")
        for f in missing_files:
            print(f"   - {f}")
        print("\nУбедитесь, что все файлы находятся в одной директории.")
        response = input("Продолжить? (да/нет): ")
        if response.lower() not in ['да', 'д', 'y', 'yes']:
            sys.exit(1)

    main()