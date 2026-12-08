
import json
import hashlib
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent
DATA_FILE = BASE / "combined_learning_materials.json"
REPORT_DIR = BASE / "audit_reports"
REPORT_FILE = REPORT_DIR / "combined_dataset_quality_report.json"

def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def add_issue(collection, material, message):
    collection.append({
        "material_id": material.get("material_id"),
        "filename": material.get("filename"),
        "issue": message
    })

def main():
    if not DATA_FILE.exists():
        print("ОШИБКА: combined_learning_materials.json не найден")
        return

    data = load_json(DATA_FILE)
    materials = data.get("materials", [])

    issues = {
        "missing_sources": [],
        "missing_metadata": [],
        "short_texts": [],
        "empty_texts": [],
        "extraction_errors": [],
        "encoding_problems": [],
        "duplicate_ids": [],
        "duplicate_texts": [],
        "missing_source_files": []
    }

    ids = Counter()
    hashes = {}
    statuses = Counter()
    formats = Counter()
    source_types = Counter()
    disciplines = Counter()

    total_chars = 0
    source_links = 0

    for item in materials:
        material_id = item.get("material_id")
        filename = item.get("filename")
        text = item.get("text") or ""
        sources = item.get("sources") or []
        status = item.get("status", "не указан")

        ids[material_id] += 1
        statuses[status] += 1
        total_chars += len(text)

        if not sources:
            add_issue(issues["missing_sources"], item,
                      "Нет ни одного исходного источника")

        if not text.strip():
            add_issue(issues["empty_texts"], item,
                      "Текст пустой")
        elif len(text.strip()) < 100:
            add_issue(issues["short_texts"], item,
                      f"Очень короткий текст: {len(text.strip())} символов")
        elif len(text.strip()) < 300:
            add_issue(issues["short_texts"], item,
                      f"Короткий текст: {len(text.strip())} символов")

        if text:
            digest = hashlib.sha256(
                text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
            ).hexdigest()

            if digest in hashes:
                issues["duplicate_texts"].append({
                    "filename": filename,
                    "duplicate_of": hashes[digest],
                    "material_id": material_id
                })
            else:
                hashes[digest] = filename

        if "\ufffd" in text or "\x00" in text:
            add_issue(issues["encoding_problems"], item,
                      "Обнаружен символ замены или нулевой байт")

        if status not in ("success", "extracted", "needs_transcription",
                          "archive_indexed", "empty_marker"):
            add_issue(issues["extraction_errors"], item,
                      f"Необычный статус: {status}")

        for source in sources:
            source_links += 1
            source_type = source.get("source_collection", "не указан")
            source_types[source_type] += 1

            discipline = source.get("discipline_name")
            topic = source.get("topic_name")

            if discipline:
                disciplines[discipline] += 1

            missing = []

            if not source.get("filename"):
                missing.append("filename")
            if not discipline:
                missing.append("discipline_name")
            if not topic:
                missing.append("topic_name")

            if source_type == "new_lxp" and not source.get("topic_url"):
                missing.append("topic_url")

            if missing:
                issues["missing_metadata"].append({
                    "material_id": material_id,
                    "filename": filename,
                    "source_collection": source_type,
                    "missing_fields": missing
                })

            source_path = source.get("source_path")
            if source_path:
                # Normalize stored Windows separators so the audit also runs on POSIX.
                path = Path(str(source_path).replace(chr(92), "/"))
                if not path.is_absolute():
                    path = BASE / path

                if not path.exists():
                    issues["missing_source_files"].append({
                        "material_id": material_id,
                        "filename": source.get("filename"),
                        "source_path": str(path)
                    })

    for material_id, count in ids.items():
        if count > 1:
            issues["duplicate_ids"].append({
                "material_id": material_id,
                "count": count
            })

    REPORT_DIR.mkdir(exist_ok=True)

    report = {
        "dataset_file": str(DATA_FILE),
        "total_materials": len(materials),
        "total_source_links": source_links,
        "total_characters": total_chars,
        "status_counts": dict(statuses),
        "source_counts": dict(source_types),
        "discipline_counts": dict(disciplines),
        "issue_counts": {
            name: len(entries) for name, entries in issues.items()
        },
        "issues": issues
    }

    REPORT_FILE.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("=" * 65)
    print("ПРОВЕРКА КАЧЕСТВА ОБЪЕДИНЁННОЙ БАЗЫ")
    print("=" * 65)
    print("Всего материалов:", len(materials))
    print("Всего исходных связей:", source_links)
    print("Всего символов:", total_chars)

    print("\nСТАТУСЫ:")
    for name, count in statuses.items():
        print(f"  {name}: {count}")

    print("\nИСТОЧНИКИ:")
    for name, count in source_types.items():
        print(f"  {name}: {count}")

    print("\nНАЙДЕННЫЕ ПРОБЛЕМЫ:")
    for name, entries in issues.items():
        print(f"  {name}: {len(entries)}")

    for name, entries in issues.items():
        if entries:
            print(f"\n--- {name.upper()} ---")
            for entry in entries[:20]:
                print(entry)

            if len(entries) > 20:
                print("... и ещё", len(entries) - 20)

    print("\n" + "=" * 65)
    print("ПОЛНЫЙ ОТЧЁТ СОХРАНЁН:")
    print(REPORT_FILE)
    print("=" * 65)

if __name__ == "__main__":
    main()
