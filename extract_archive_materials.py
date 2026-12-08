import json
from pathlib import Path
from datetime import datetime, timezone

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "archive_extracted"
OUTPUT = SOURCE / "archive_materials.json"

TEXT_EXTENSIONS = {
    ".md", ".txt", ".py", ".sql", ".yaml", ".yml",
    ".html", ".htm", ".css", ".csv", ".json", ".sh",
    ".r", ".xml", ".ini", ".toml"
}

def read_text_file(path):
    for encoding in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            return path.read_text(encoding=encoding), encoding
        except UnicodeDecodeError:
            continue

    return path.read_text(encoding="utf-8", errors="replace"), "utf-8-replace"

def extract_pdf(path):
    reader = PdfReader(str(path))
    pages = []

    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append({
            "page": number,
            "text": text
        })

    return "\n\n".join(
        f"[Страница {p['page']}]\n{p['text']}" for p in pages
    ), len(pages)

def get_context(relative_path):
    parts = relative_path.parts

    if parts[0] == "01_docker_compose":
        return {
            "discipline": "Введение в DevSecOps",
            "topic": "Compose"
        }

    if parts[0] == "02_cmps":
        return {
            "discipline": "Введение в DevSecOps",
            "topic": "Compose"
        }

    if parts[0] == "03_merch_shop_buggy":
        return {
            "discipline": "Тестирование. Проектирование тестов",
            "topic": "Устранение дефектов ПО"
        }

    return {"discipline": None, "topic": None}

materials = []
errors = []

for path in sorted(SOURCE.rglob("*")):
    if not path.is_file():
        continue

    if path.name == "archive_extraction_report.json":
        continue

    relative = path.relative_to(SOURCE)
    extension = path.suffix.lower()
    filename = path.name

    item = {
        "filename": filename,
        "relative_path": str(relative),
        "format": extension or ("dockerfile" if filename.lower() == "dockerfile" else "other"),
        "discipline_name": get_context(relative)["discipline"],
        "topic_name": get_context(relative)["topic"],
        "source": "archive",
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "text": "",
        "text_length": 0,
        "status": "success",
        "error": None
    }

    try:
        if extension == ".pdf":
            text, page_count = extract_pdf(path)
            item["text"] = text
            item["page_count"] = page_count

        elif extension in TEXT_EXTENSIONS or filename.lower() in (
            "dockerfile", "requirements.txt"
        ):
            text, encoding = read_text_file(path)
            item["text"] = text
            item["encoding"] = encoding

        elif filename == ".gitkeep":
            item["status"] = "empty_marker"

        else:
            item["status"] = "unsupported"

        item["text_length"] = len(item["text"])

        if item["status"] == "success" and not item["text"].strip():
            item["status"] = "empty"

    except Exception as exc:
        item["status"] = "error"
        item["error"] = str(exc)
        errors.append({
            "file": str(relative),
            "error": str(exc)
        })

    materials.append(item)

result = {
    "project": "LXP AI Parser",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "source_directory": str(SOURCE),
    "total_files": len(materials),
    "successful": sum(x["status"] == "success" for x in materials),
    "empty": sum(x["status"] in ("empty", "empty_marker") for x in materials),
    "unsupported": sum(x["status"] == "unsupported" for x in materials),
    "errors_count": len(errors),
    "total_characters": sum(x["text_length"] for x in materials),
    "materials": materials,
    "errors": errors
}

OUTPUT.write_text(
    json.dumps(result, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 60)
print("ИЗВЛЕЧЕНИЕ МАТЕРИАЛОВ ИЗ АРХИВОВ")
print("=" * 60)
print("Всего файлов:", result["total_files"])
print("Успешно обработано:", result["successful"])
print("Пустых файлов:", result["empty"])
print("Неподдерживаемых:", result["unsupported"])
print("Ошибок:", result["errors_count"])
print("Всего символов:", result["total_characters"])
print("Результат:", OUTPUT)

if errors:
    print("\nОШИБКИ:")
    for error in errors:
        print("-", error["file"], ":", error["error"])

print("=" * 60)
