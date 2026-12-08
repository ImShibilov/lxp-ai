import json
import hashlib
from pathlib import Path
from collections import defaultdict

ROOT = Path.cwd()

SITE_FILE = ROOT / "extracted_site_materials.json"
ARCHIVE_FILE = ROOT / "archive_extracted" / "archive_materials.json"
OUTPUT_FILE = ROOT / "combined_learning_materials.json"

def load_json(path):
    if not path.exists():
        raise FileNotFoundError(f"Не найден файл: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))

site_data = load_json(SITE_FILE)
archive_data = load_json(ARCHIVE_FILE)

site_items = site_data.get("materials", [])
archive_items = archive_data.get("materials", [])

print("=" * 65)
print("ОБЪЕДИНЕНИЕ УЧЕБНЫХ МАТЕРИАЛОВ")
print("=" * 65)
print("Материалов с сайта:", len(site_items))
print("Записей из архивов:", len(archive_items))

# Сюда попадут уникальные материалы.
unique_materials = {}

# Счётчики и статистика.
source_records = []
duplicate_count = 0
empty_count = 0
error_count = 0

def make_hash(text):
    # Нормализуем только переносы строк.
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

def prepare_source(item, source_name):
    # Сохраняем все исходные поля, кроме полного текста.
    metadata = {
        key: value
        for key, value in item.items()
        if key != "text"
    }

    metadata["source_collection"] = source_name
    return metadata

collections = [
    ("new_lxp", site_items),
    ("archives", archive_items),
]

for source_name, items in collections:
    for item in items:
        text = item.get("text") or ""
        status = item.get("status", "unknown")

        source_info = prepare_source(item, source_name)

        if status == "error":
            error_count += 1

        if not text.strip():
            empty_count += 1

            # Пустые записи не объединяем между собой.
            unique_id = (
                "empty_" + hashlib.sha256(
                    (
                        source_name
                        + str(item.get("filename", ""))
                        + str(item.get("source_path", item.get("relative_path", "")))
                        + str(len(source_records))
                    ).encode("utf-8")
                ).hexdigest()
            )

            unique_materials[unique_id] = {
                "material_id": unique_id,
                "content_hash": None,
                "filename": item.get("filename"),
                "format": item.get("format"),
                "text": "",
                "text_length": 0,
                "status": status,
                "sources": [source_info],
            }

            source_records.append(source_info)
            continue

        content_hash = make_hash(text)
        unique_id = "sha256_" + content_hash

        if unique_id in unique_materials:
            # Точный дубликат текста: сохраняем новую привязку к источнику.
            unique_materials[unique_id]["sources"].append(source_info)
            duplicate_count += 1
        else:
            unique_materials[unique_id] = {
                "material_id": unique_id,
                "content_hash": content_hash,
                "filename": item.get("filename"),
                "format": item.get("format"),
                "text": text,
                "text_length": len(text),
                "status": status,
                "sources": [source_info],
            }

        source_records.append(source_info)

materials = list(unique_materials.values())

# Статистика по источникам и дисциплинам.
by_source = defaultdict(int)
by_discipline = defaultdict(int)
by_format = defaultdict(int)

for material in materials:
    for source in material["sources"]:
        by_source[source["source_collection"]] += 1

        discipline = source.get("discipline_name") or "Не указана"
        by_discipline[discipline] += 1

        file_format = source.get("format") or "Не указан"
        by_format[file_format] += 1

result = {
    "project": "LXP AI Parser",
    "dataset_type": "combined_learning_materials",
    "description": (
        "Объединённая база материалов New LXP и извлечённых архивов. "
        "Одинаковый текст объединён с сохранением всех исходных привязок."
    ),
    "source_files": [
        str(SITE_FILE),
        str(ARCHIVE_FILE),
    ],
    "statistics": {
        "site_records": len(site_items),
        "archive_records": len(archive_items),
        "total_source_records": len(source_records),
        "unique_materials": len(materials),
        "duplicate_records_merged": duplicate_count,
        "empty_records": empty_count,
        "error_records": error_count,
        "total_text_characters": sum(
            len(item["text"]) for item in materials
        ),
        "materials_by_source_links": dict(by_source),
        "source_links_by_discipline": dict(by_discipline),
        "source_links_by_format": dict(by_format),
    },
    "materials": materials,
}

# Контроль: ни одна исходная запись не должна потеряться.
saved_source_count = sum(len(item["sources"]) for item in materials)

if saved_source_count != len(source_records):
    raise RuntimeError(
        f"Потеря записей: было {len(source_records)}, "
        f"сохранено {saved_source_count}"
    )

# Записываем только новый файл.
OUTPUT_FILE.write_text(
    json.dumps(result, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("\nРЕЗУЛЬТАТ:")
print("Всего исходных записей:", len(source_records))
print("Уникальных материалов:", len(materials))
print("Объединено дубликатов:", duplicate_count)
print("Пустых записей:", empty_count)
print("Ошибок в исходных записях:", error_count)
print("Символов в уникальных материалах:", result["statistics"]["total_text_characters"])
print("Проверка сохранности записей:", saved_source_count, "/", len(source_records))
print("\nПо источникам:", dict(by_source))
print("\nПо дисциплинам:")
for name, count in sorted(by_discipline.items()):
    print(f"  {name}: {count}")

print("\nНовый файл:", OUTPUT_FILE)
print("=" * 65)
