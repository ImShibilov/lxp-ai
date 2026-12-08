import csv
import json
import re
import hashlib
import zipfile
import tempfile

from pathlib import Path
from collections import Counter

from pypdf import PdfReader
from pptx import Presentation
from docx import Document
from openpyxl import load_workbook
import py7zr


BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
OUTPUT_FILE = BASE_DIR / "extracted_site_materials.json"


def safe_name(value):
    value = re.sub(r'[<>:"/\\|?*]', "_", str(value or "unknown"))
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .")[:100] or "unknown"


def short_hash(value):
    return hashlib.sha256(
        str(value).encode("utf-8")
    ).hexdigest()[:10]


def get_file_path(item):
    discipline = item.get("discipline_name") or "unknown"
    topic = item.get("topic_name") or "unknown"
    filename = item.get("filename") or ""

    folder = (
        BASE_DIR
        / "downloads_site"
        / f"{safe_name(discipline)}_{short_hash(item.get('discipline_url', discipline))}"
        / f"{safe_name(topic)}_{short_hash(item.get('topic_url', topic))}"
    )

    return folder / safe_name(filename)


def get_file_id(item):
    value = "|".join([
        str(item.get("discipline_url", "")),
        str(item.get("topic_url", "")),
        str(item.get("filename", "")),
    ])

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_text_file(path):
    encodings = ["utf-8-sig", "utf-8", "cp1251", "latin-1"]

    for encoding in encodings:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue

    return path.read_text(encoding="utf-8", errors="replace")


def extract_pdf(path):
    reader = PdfReader(str(path))
    pages = []

    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = text.replace("\x00", "")
        pages.append(f"\n--- Page {number} ---\n{text}")

    return "\n".join(pages)

def extract_pptx(path):
    presentation = Presentation(str(path))
    parts = []

    for slide_number, slide in enumerate(presentation.slides, start=1):
        parts.append(f"\n--- Слайд {slide_number} ---")

        for shape in slide.shapes:
            if shape.has_text_frame:
                text = shape.text.strip()
                if text:
                    parts.append(text)

            if shape.has_table:
                for row in shape.table.rows:
                    cells = [
                        cell.text.strip()
                        for cell in row.cells
                    ]
                    parts.append(" | ".join(cells))

    return "\n".join(parts)


def extract_docx(path):
    document = Document(str(path))
    parts = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)

    for table_number, table in enumerate(document.tables, start=1):
        parts.append(f"\n--- Таблица {table_number} ---")

        for row in table.rows:
            cells = [
                cell.text.strip()
                for cell in row.cells
            ]
            parts.append(" | ".join(cells))

    return "\n".join(parts)


def extract_xlsx(path):
    workbook = load_workbook(
        filename=path,
        read_only=True,
        data_only=True
    )

    parts = []

    try:
        for sheet in workbook.worksheets:
            parts.append(f"\n--- Лист: {sheet.title} ---")

            for row in sheet.iter_rows(values_only=True):
                values = [
                    str(value) if value is not None else ""
                    for value in row
                ]

                if any(values):
                    parts.append(" | ".join(values))
    finally:
        workbook.close()

    return "\n".join(parts)


def extract_csv(path):
    content = read_text_file(path)

    try:
        dialect = csv.Sniffer().sniff(content[:4096])
    except csv.Error:
        dialect = csv.excel

    rows = []

    reader = csv.reader(content.splitlines(), dialect)

    for row in reader:
        rows.append(" | ".join(row))

    return "\n".join(rows)


def extract_archive(path):
    names = []

    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path, "r") as archive:
            names = archive.namelist()

    elif path.suffix.lower() == ".7z":
        with py7zr.SevenZipFile(path, mode="r") as archive:
            names = archive.getnames()

    return "\n".join(names), names


def extract_material(path):
    extension = path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf(path), "extracted"

    if extension == ".pptx":
        return extract_pptx(path), "extracted"

    if extension == ".docx":
        return extract_docx(path), "extracted"

    if extension == ".xlsx":
        return extract_xlsx(path), "extracted"

    if extension == ".csv":
        return extract_csv(path), "extracted"

    if extension in (
        ".py", ".r", ".sh", ".sql",
        ".md", ".txt", ".json"
    ):
        return read_text_file(path), "extracted"

    if extension in (".zip", ".7z"):
        text, names = extract_archive(path)
        return text, "archive_indexed"

    if extension == ".mp3":
        return "", "needs_transcription"

    return "", "unsupported"


def load_existing_results():
    if not OUTPUT_FILE.exists():
        return {}

    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        materials = data.get("materials", [])

        return {
            item["file_id"]: item
            for item in materials
            if item.get("file_id")
        }

    except Exception as error:
        print("Не удалось прочитать предыдущий результат:", error)
        return {}


def save_results(materials):
    data = {
        "project": "LXP AI Parser",
        "total_files": len(materials),
        "materials": list(materials.values())
    }

    temporary_file = OUTPUT_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    temporary_file.replace(OUTPUT_FILE)


def main():
    print("=" * 65)
    print("ИЗВЛЕЧЕНИЕ МАТЕРИАЛОВ НОВОЙ ИНВЕНТАРИЗАЦИИ")
    print("=" * 65)

    if not INVENTORY_FILE.exists():
        print("ОШИБКА: site_file_inventory.json не найден")
        return

    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        inventory = json.load(file)

    records = inventory.get("files", [])

    if not records:
        print("В инвентаризации нет файлов")
        return

    materials = load_existing_results()

    stats = Counter()
    errors = []

    print("Файлов в инвентаризации:", len(records))
    print("Предыдущих результатов:", len(materials))
    print()

    for number, item in enumerate(records, start=1):
        filename = item.get("filename") or "без названия"
        file_path = get_file_path(item)
        file_id = get_file_id(item)

        print(f"[{number}/{len(records)}] {filename}")

        result = {
            "file_id": file_id,
            "filename": filename,
            "discipline_name": item.get("discipline_name"),
            "discipline_url": item.get("discipline_url"),
            "topic_name": item.get("topic_name"),
            "topic_url": item.get("topic_url"),
            "source_path": str(file_path.relative_to(BASE_DIR)),
            "format": file_path.suffix.lower(),
            "file_size": None,
            "text": "",
            "status": "",
            "error": None,
            "archive_contents": []
        }

        try:
            if not file_path.exists():
                raise FileNotFoundError(
                    f"Файл не найден: {file_path}"
                )

            result["file_size"] = file_path.stat().st_size

            if result["file_size"] == 0:
                raise ValueError("Файл пустой")

            text, status = extract_material(file_path)

            result["text"] = text
            result["status"] = status

            if status == "archive_indexed":
                result["archive_contents"] = (
                    text.splitlines() if text else []
                )

            stats[status] += 1

            print(
                f"  Статус: {status}; "
                f"символов: {len(text)}"
            )

        except Exception as error:
            result["status"] = "error"
            result["error"] = str(error)

            stats["error"] += 1
            errors.append({
                "filename": filename,
                "error": str(error)
            })

            print("  ОШИБКА:", error)

        materials[file_id] = result

    save_results(materials)

    print("\n" + "=" * 65)
    print("ИЗВЛЕЧЕНИЕ ЗАВЕРШЕНО")
    print("=" * 65)

    print("Файлов в инвентаризации:", len(records))
    print("Всего результатов в базе:", len(materials))
    print("Извлечено текста:", stats["extracted"])
    print("Проиндексировано архивов:", stats["archive_indexed"])
    print("Требуют распознавания аудио:", stats["needs_transcription"])
    print("Неподдерживаемых форматов:", stats["unsupported"])
    print("Ошибок:", stats["error"])

    total_chars = sum(
        len(item.get("text", ""))
        for item in materials.values()
    )

    print("Всего символов текста:", total_chars)
    print("Результат:", OUTPUT_FILE)

    if errors:
        print("\nСПИСОК ОШИБОК:")
        for error in errors:
            print("-", error["filename"], ":", error["error"])

    print("=" * 65)


if __name__ == "__main__":
    main()