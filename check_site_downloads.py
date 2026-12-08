
import json
import re
import hashlib
from pathlib import Path
from collections import Counter


BASE_DIR = Path(__file__).resolve().parent
INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
OUTPUT_DIR = BASE_DIR / "downloads_site"


def safe_name(value):
    value = str(value or "unknown")
    value = re.sub(r'[<>:"/\\|?*]', "_", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .")[:100] or "unknown"


def short_hash(value):
    return hashlib.sha256(
        str(value).encode("utf-8")
    ).hexdigest()[:10]


def make_output_path(item):
    discipline = safe_name(item.get("discipline_name"))
    topic = safe_name(item.get("topic_name"))

    discipline_id = short_hash(
        item.get("discipline_url", discipline)
    )

    topic_id = short_hash(
        item.get("topic_url", topic)
    )

    folder = (
        OUTPUT_DIR
        / f"{discipline}_{discipline_id}"
        / f"{topic}_{topic_id}"
    )

    # Важно: ничего не создаём, только вычисляем путь.
    return folder / safe_name(item["filename"])


def check_file(path):
    if not path.exists():
        return False, "ФАЙЛ ОТСУТСТВУЕТ"

    if not path.is_file():
        return False, "ПУТЬ НЕ ЯВЛЯЕТСЯ ФАЙЛОМ"

    if path.stat().st_size == 0:
        return False, "ФАЙЛ ПУСТОЙ"

    if path.suffix.lower() == ".pdf":
        with open(path, "rb") as file:
            if not file.read(8).startswith(b"%PDF-"):
                return False, "НЕВЕРНАЯ СИГНАТУРА PDF"

    return True, "OK"


def main():
    print("=" * 65)
    print("ПРОВЕРКА СКАЧАННЫХ ФАЙЛОВ NEW LXP")
    print("РЕЖИМ: ТОЛЬКО ЧТЕНИЕ")
    print("=" * 65)

    if not INVENTORY_FILE.exists():
        print("ОШИБКА: site_file_inventory.json не найден")
        return

    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        records = data.get("files", [])
    else:
        print("ОШИБКА: неизвестная структура inventory")
        return

    if not isinstance(records, list):
        print("ОШИБКА: список файлов не найден в inventory")
        return

    total = 0
    valid_count = 0
    invalid_count = 0
    errors = Counter()

    print("Файлов в инвентаризации:", len(records))
    print("Папка материалов:", OUTPUT_DIR)
    print()

    for item in records:
        if not isinstance(item, dict):
            continue

        if not item.get("topic_url") or not item.get("filename"):
            continue

        total += 1
        path = make_output_path(item)
        valid, message = check_file(path)

        if valid:
            valid_count += 1
        else:
            invalid_count += 1
            errors[message] += 1

            print("-" * 65)
            print("ПРОБЛЕМА:", message)
            print("Дисциплина:", item.get("discipline_name"))
            print("Тема:", item.get("topic_name"))
            print("Файл:", item.get("filename"))
            print("Ожидаемый путь:", path)

    print()
    print("=" * 65)
    print("ИТОГ ПРОВЕРКИ")
    print("=" * 65)
    print("Всего проверено:", total)
    print("Файлов в порядке:", valid_count)
    print("Файлов с проблемами:", invalid_count)

    if errors:
        print()
        print("РАСПРЕДЕЛЕНИЕ ПРОБЛЕМ:")
        for error, count in errors.items():
            print(f"{error}: {count}")

    print()
    print("Проверка завершена.")
    print("Файлы и журнал прогресса не изменялись.")


if __name__ == "__main__":
    main()
