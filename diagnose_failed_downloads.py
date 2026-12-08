
import json
import hashlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
PROGRESS_FILE = BASE_DIR / "site_download_progress.json"


def make_item_key(item):
    raw = "|".join([
        str(item.get("discipline_url", "")),
        str(item.get("topic_url", "")),
        str(item.get("filename", ""))
    ])

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def main():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        inventory = json.load(file)

    if isinstance(inventory, dict):
        for name in ("files", "items", "inventory", "results"):
            if isinstance(inventory.get(name), list):
                inventory = inventory[name]
                break

    with open(PROGRESS_FILE, "r", encoding="utf-8") as file:
        progress = json.load(file)

    progress_items = progress.get("items", {})

    failed = []

    for item in inventory:
        key = make_item_key(item)
        record = progress_items.get(key, {})

        if record.get("status") == "error":
            failed.append(item)

    print("=" * 65)
    print("СПИСОК ПРОБЛЕМНЫХ ФАЙЛОВ")
    print("=" * 65)
    print("Всего:", len(failed))

    for number, item in enumerate(failed, start=1):
        print()
        print("-" * 65)
        print(f"ОШИБКА {number}")
        print("Дисциплина:", item.get("discipline_name"))
        print("Тема:", item.get("topic_name"))
        print("Файл:", item.get("filename"))
        print("Расширение:", item.get("extension"))
        print("Причина:", progress_items[
            make_item_key(item)
        ].get("reason", "Не указана"))

    print()
    print("=" * 65)
    print("АНАЛИЗ ЗАВЕРШЁН")
    print("=" * 65)


if __name__ == "__main__":
    main()
