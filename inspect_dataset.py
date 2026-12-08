
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATASET_FILE = BASE_DIR / "learning_dataset.json"


def main():
    with open(DATASET_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("=" * 60)
    print("ПРОВЕРКА УЧЕБНОЙ БАЗЫ")
    print("=" * 60)

    print("\nФАЙЛЫ БЕЗ ПРИВЯЗКИ К ТЕМАМ:")

    unmatched = data.get("unmatched_materials", [])

    if not unmatched:
        print("Таких файлов нет.")

    for number, material in enumerate(unmatched, start=1):
        print(f"\n{number}. {material['filename']}")
        print(f"   Формат: {material['format']}")
        print(f"   Символов: {material['text_length']}")

    print("\n" + "=" * 60)
    print("ТЕМЫ БЕЗ МАТЕРИАЛОВ:")

    empty_topics = [
        topic for topic in data["topics"]
        if not topic["materials"]
    ]

    for topic in empty_topics:
        print(
            f"{topic['topic_number']:02d}. "
            f"{topic['topic_name']}"
        )

    print("\n" + "=" * 60)
    print("ПУСТЫЕ ТЕКСТЫ В ПРИВЯЗАННЫХ ФАЙЛАХ:")

    empty_texts = []

    for topic in data["topics"]:
        for material in topic["materials"]:
            if not material.get("text", "").strip():
                empty_texts.append(material["filename"])

    if empty_texts:
        for filename in empty_texts:
            print(filename)
    else:
        print("Пустых текстов нет.")

    print("\n" + "=" * 60)
    print("ПРОВЕРКА ЗАВЕРШЕНА")


if __name__ == "__main__":
    main()
