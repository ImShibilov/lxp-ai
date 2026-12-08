
import json
from pathlib import Path
from collections import Counter


BASE_DIR = Path(__file__).resolve().parent


def load_json(path):
    if not path.exists():
        return None

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    print("=" * 65)
    print("АУДИТ МАТЕРИАЛОВ И БАЗЫ ЗНАНИЙ")
    print("РЕЖИМ: ТОЛЬКО ЧТЕНИЕ")
    print("=" * 65)

    # 1. Новая инвентаризация
    inventory = load_json(BASE_DIR / "site_file_inventory.json")

    if not isinstance(inventory, dict):
        print("ОШИБКА: inventory не найден или имеет другую структуру")
        return

    records = inventory.get("files", [])

    formats = Counter()
    existing = 0
    missing = 0
    empty = 0

    for item in records:
        filename = item.get("filename", "")
        ext = Path(filename).suffix.lower() or "[без расширения]"
        formats[ext] += 1

        discipline = item.get("discipline_name") or "unknown"
        topic = item.get("topic_name") or "unknown"

        from hashlib import sha256
        import re

        def safe_name(value):
            value = re.sub(r'[<>:"/\\|?*]', "_", str(value or "unknown"))
            value = re.sub(r"\s+", " ", value)
            return value.strip(" .")[:100] or "unknown"

        def short_hash(value):
            return sha256(str(value).encode("utf-8")).hexdigest()[:10]

        folder = (
            BASE_DIR / "downloads_site"
            / f"{safe_name(discipline)}_{short_hash(item.get('discipline_url', discipline))}"
            / f"{safe_name(topic)}_{short_hash(item.get('topic_url', topic))}"
        )

        path = folder / safe_name(filename)

        if not path.exists():
            missing += 1
        elif path.stat().st_size == 0:
            empty += 1
        else:
            existing += 1

    print("\n1. НОВАЯ ИНВЕНТАРИЗАЦИЯ")
    print("Файлов:", len(records))
    print("На диске:", existing)
    print("Отсутствуют:", missing)
    print("Пустые:", empty)

    print("\nФОРМАТЫ НОВЫХ ФАЙЛОВ:")
    for ext, count in sorted(formats.items()):
        print(f"{ext}: {count}")

    # 2. Старое извлечение
    extracted = load_json(BASE_DIR / "extracted_materials.json")

    print("\n2. СТАРОЕ ИЗВЛЕЧЕНИЕ")

    if isinstance(extracted, dict):
        materials = extracted.get("materials", [])
        print("Файлов найдено при старом извлечении:",
              extracted.get("total_files"))
        print("Обработано:", extracted.get("processed_files"))
        print("Ошибок:", extracted.get("error_count"))
        print("Записей материалов:", len(materials))

        extracted_formats = Counter()
        roots = Counter()
        empty_texts = 0

        for material in materials:
            extracted_formats[material.get("format", "")] += 1
            path = str(material.get("path", ""))
            roots[path.split("/")[0] if path else "[нет пути]"] += 1

            if not material.get("text", "").strip():
                empty_texts += 1

        print("Пустых текстов:", empty_texts)
        print("Папки-источники:")
        for root, count in roots.items():
            print(f"  {root}: {count}")

        print("Форматы:")
        for ext, count in sorted(extracted_formats.items()):
            print(f"  {ext}: {count}")
    else:
        print("Файл извлечения отсутствует или имеет другую структуру")

    # 3. Старая учебная база
    dataset = load_json(BASE_DIR / "learning_dataset.json")

    print("\n3. СТАРАЯ УЧЕБНАЯ БАЗА")

    if isinstance(dataset, dict):
        topics = dataset.get("topics", [])
        print("Курс:", dataset.get("course"))
        print("Всего тем:", dataset.get("total_topics"))
        print("Материалов:", dataset.get("total_materials"))
        print("Без привязки:", dataset.get("unmatched_materials_count"))
        print("Фактическое число тем:", len(topics))
    else:
        print("Учебная база отсутствует или имеет другую структуру")

    # 4. Файлы структуры курсов
    print("\n4. ФАЙЛЫ СТРУКТУРЫ КУРСОВ")

    for name in ("topics.json", "all_topics.json"):
        path = BASE_DIR / name
        if not path.exists():
            print(name, "- отсутствует")
            continue

        data = load_json(path)

        if isinstance(data, list):
            print(name, "- записей:", len(data))
        elif isinstance(data, dict):
            print(name, "- ключи:", list(data.keys()))
        else:
            print(name, "- неизвестная структура")

    print("\n" + "=" * 65)
    print("АУДИТ ЗАВЕРШЁН. НИКАКИЕ ФАЙЛЫ НЕ ИЗМЕНЯЛИСЬ.")
    print("=" * 65)


if __name__ == "__main__":
    main()
