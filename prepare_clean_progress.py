
import json
import hashlib
from pathlib import Path
from copy import deepcopy


BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
PROGRESS_FILE = BASE_DIR / "site_download_progress.json"
OUTPUT_FILE = BASE_DIR / "site_download_progress_cleaned.json"


def make_item_key(item):
    raw = (
        f"{item.get('discipline_url', '')}|"
        f"{item.get('topic_url', '')}|"
        f"{item.get('filename', '')}"
    )

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def main():
    print("=" * 65)
    print("ПОДГОТОВКА ОЧИЩЕННОЙ КОПИИ ЖУРНАЛА")
    print("ОРИГИНАЛ НЕ ИЗМЕНЯЕТСЯ")
    print("=" * 65)

    with open(INVENTORY_FILE, "r", encoding="utf-8") as f:
        inventory = json.load(f)

    with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
        progress = json.load(f)

    records = inventory.get("files", [])
    old_items = progress.get("items", {})

    if not isinstance(records, list) or not isinstance(old_items, dict):
        print("ОШИБКА: неожиданная структура файлов")
        return

    expected = {}

    for item in records:
        key = make_item_key(item)

        if key in expected:
            print("ОШИБКА: повторяющийся ключ в inventory:", key)
            return

        expected[key] = item

    print("Файлов в inventory:", len(records))
    print("Записей в исходном журнале:", len(old_items))

    cleaned_items = {}
    missing = []
    unsuccessful = []

    for key in expected:
        record = old_items.get(key)

        if record is None:
            missing.append(key)
            continue

        if record.get("status") != "success":
            unsuccessful.append((key, record.get("status")))

        cleaned_items[key] = record

    print("Найдено записей нового формата:", len(cleaned_items))
    print("Отсутствуют:", len(missing))
    print("Неуспешные записи:", len(unsuccessful))

    if missing or unsuccessful or len(cleaned_items) != len(records):
        print()
        print("ОСТАНОВКА: безопасная очистка не подтверждена.")
        print("Новая копия не создана.")
        return

    cleaned_progress = deepcopy(progress)
    cleaned_progress["items"] = cleaned_items

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            cleaned_progress,
            f,
            ensure_ascii=False,
            indent=2
        )

    print()
    print("=" * 65)
    print("КОПИЯ УСПЕШНО ПОДГОТОВЛЕНА")
    print("=" * 65)
    print("Сохранено записей:", len(cleaned_items))
    print("Старых записей исключено:", len(old_items) - len(cleaned_items))
    print("Новый файл:", OUTPUT_FILE)
    print()
    print("Исходный журнал не изменён.")


if __name__ == "__main__":
    main()
