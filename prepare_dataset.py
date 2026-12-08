
import json
import re
from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).resolve().parent

TOPICS_FILE = BASE_DIR / "topics.json"
MATERIALS_FILE = BASE_DIR / "extracted_materials.json"
OUTPUT_FILE = BASE_DIR / "learning_dataset.json"

# Ручные привязки файлов, которые скачивались во время тестов
MANUAL_MAPPING = {
    "Tema_1.1.pdf": 2,
    "Tema_1.1.txt": 2,

    "test_1_csv_to_parquet.py": 9,
    "test_2_template_formats.py": 9,
    "test_3_Tema_2.4.pdf": 9,
    "test_4_Big_Data_Тема_2_4_Форматы_данных_10_слайдов_v7.pptx": 9,
    "test_5_отчёт_проверки_каталога.csv": 9
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    topics = load_json(TOPICS_FILE)
    extracted = load_json(MATERIALS_FILE)

    dataset = []

    for number, topic in enumerate(topics, start=1):
        dataset.append({
            "topic_number": number,
            "topic_name": topic.get("name", ""),
            "topic_url": topic.get("url", ""),
            "materials": []
        })

    unmatched = []
    assigned = set()

    for material in extracted.get("materials", []):
        filename = material.get("filename", "")

        # Сначала проверяем ручную привязку тестовых файлов
        if filename in MANUAL_MAPPING:
            topic_number = MANUAL_MAPPING[filename]

        else:
            match = re.match(
                r"topic_(\d+)_",
                filename,
                re.IGNORECASE
            )

            if not match:
                unmatched.append(material)
                continue

            topic_number = int(match.group(1))

        if not 1 <= topic_number <= len(dataset):
            unmatched.append(material)
            continue

        dataset[topic_number - 1]["materials"].append({
            "filename": filename,
            "format": material.get("format", ""),
            "text_length": material.get("text_length", 0),
            "text": material.get("text", "")
        })

        assigned.add(filename)

    result = {
        "course": "Big Data",
        "total_topics": len(dataset),
        "total_materials": sum(
            len(topic["materials"]) for topic in dataset
        ),
        "unmatched_materials_count": len(unmatched),
        "topics": dataset,
        "unmatched_materials": unmatched
    }

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    topics_with_files = sum(
        1 for topic in dataset if topic["materials"]
    )

    format_counts = Counter(
        material["format"]
        for topic in dataset
        for material in topic["materials"]
    )

    print("\n" + "=" * 55)
    print("ОБНОВЛЕНИЕ БАЗЫ ЗАВЕРШЕНО")
    print("=" * 55)
    print(f"Всего тем: {len(dataset)}")
    print(f"Тем с материалами: {topics_with_files}")
    print(f"Привязано файлов: {result['total_materials']}")
    print(f"Файлов без привязки: {len(unmatched)}")

    print("\nФорматы:")
    for ext, count in sorted(format_counts.items()):
        print(f"{ext}: {count}")

    print("\nНепривязанные файлы:")
    for material in unmatched:
        print(material.get("filename"))

    print(f"\nРезультат: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
