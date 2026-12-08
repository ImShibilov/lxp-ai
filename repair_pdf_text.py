import json
from pathlib import Path
from pypdf import PdfReader

root = Path.cwd()
json_path = root / "extracted_site_materials.json"

data = json.loads(json_path.read_text(encoding="utf-8"))
materials = data["materials"]

updated = 0
total_removed = 0
problems = []

for item in materials:
    old_text = item.get("text") or ""
    if "\x00" not in old_text:
        continue

    filename = item.get("filename", "")
    source_path = item.get("source_path", "")

    if not filename.lower().endswith(".pdf") and not str(source_path).lower().endswith(".pdf"):
        problems.append(f"Нулевые символы не в PDF: {filename}")
        continue

    path = Path(source_path)
    if not path.is_absolute():
        path = root / path

    if not path.is_file():
        problems.append(f"Не найден исходный PDF: {source_path}")
        continue

    reader = PdfReader(str(path))
    pages = []

    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(f"\n--- Page {number} ---\n{text}")

    new_text = "\n".join(pages)

    if "\x00" in new_text:
        problems.append(f"Нулевые символы остались после извлечения: {filename}")
        continue

    total_removed += old_text.count("\x00")
    item["text"] = new_text
    item["text_length"] = len(new_text)
    updated += 1

if problems:
    print("ОБНАРУЖЕНЫ ПРОБЛЕМЫ. JSON НЕ СОХРАНЁН.")
    for problem in problems:
        print("-", problem)
    raise SystemExit(1)

if updated == 0:
    print("Записей с нулевыми символами не найдено. Файл не изменён.")
    raise SystemExit(0)

json_path.write_text(
    json.dumps(data, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("ОБНОВЛЕНИЕ ЗАВЕРШЕНО")
print("Обновлено PDF-записей:", updated)
print("Удалено нулевых символов:", total_removed)
print("Остальные материалы не изменялись.")
print("Файл:", json_path)
