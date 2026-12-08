
import json
from pathlib import Path

FILE = Path(__file__).resolve().parent / "site_file_inventory.json"


def inspect(value, path="root"):
    if isinstance(value, dict):
        if "filename" in value or "topic_name" in value:
            print("\nНайдена запись:")
            print("Путь:", path)
            print("Поля:", list(value.keys()))
            print("Дисциплина:", value.get("discipline_name"))
            print("Тема:", value.get("topic_name"))
            print("Файл:", value.get("filename"))

        for key, child in value.items():
            if isinstance(child, (dict, list)):
                inspect(child, f"{path}.{key}")

    elif isinstance(value, list):
        for index, child in enumerate(value):
            if isinstance(child, (dict, list)):
                inspect(child, f"{path}[{index}]")


def main():
    if not FILE.exists():
        print("Файл site_file_inventory.json не найден.")
        return

    with open(FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    print("=" * 60)
    print("СТРУКТУРА site_file_inventory.json")
    print("=" * 60)
    print("Корневой тип:", type(data).__name__)

    if isinstance(data, dict):
        print("Корневые ключи:", list(data.keys()))
    elif isinstance(data, list):
        print("Количество элементов:", len(data))

    inspect(data)


if __name__ == "__main__":
    main()
