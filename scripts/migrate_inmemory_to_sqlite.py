import sys
from pathlib import Path


CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.migration import migrate_legacy_snapshot


def main():
    if len(sys.argv) != 2:
        print("Использование: python scripts/migrate_inmemory_to_sqlite.py <snapshot.json>")
        raise SystemExit(1)

    result = migrate_legacy_snapshot(sys.argv[1])
    print("Миграция завершена")
    print(f"Пользователи: {result['users']}")
    print(f"Объекты: {result['projects']}")
    print(f"Работы: {result['tasks']}")
    print(f"Фото: {result['photos']}")
    print(f"Отчеты: {result['reports']}")


if __name__ == "__main__":
    main()
