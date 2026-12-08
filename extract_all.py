
import json
import csv
from pathlib import Path

from pypdf import PdfReader
from pptx import Presentation


BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = BASE_DIR / "downloads"
OUTPUT_FILE = BASE_DIR / "extracted_materials.json"

SUPPORTED_FORMATS = {
    ".pdf",
    ".pptx",
    ".csv",
    ".py",
    ".txt",
    ".md",
    ".json"
}


def extract_text(file_path):
    ext = file_path.suffix.lower()

    if ext == ".pdf":
        reader = PdfReader(str(file_path))
        pages = []

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            pages.append(
                f"--- Страница {page_number} ---\n{text}"
            )

        return "\n\n".join(pages)

    elif ext == ".pptx":
        presentation = Presentation(str(file_path))
        slides = []

        for slide_number, slide in enumerate(
            presentation.slides, start=1
        ):
            slide_text = []

            for shape in slide.shapes:
                if shape.has_text_frame:
                    text = shape.text.strip()
                    if text:
                        slide_text.append(text)

                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [
                            cell.text.strip()
                            for cell in row.cells
                        ]
                        slide_text.append(" | ".join(cells))

            slides.append(
                f"--- Слайд {slide_number} ---\n"
                + "\n".join(slide_text)
            )

        return "\n\n".join(slides)

    elif ext == ".csv":
        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:
            sample = file.read(4096)
            file.seek(0)

            try:
                delimiter = csv.Sniffer().sniff(
                    sample,
                    delimiters=";,\t"
                ).delimiter
            except csv.Error:
                delimiter = ";"

            reader = csv.reader(file, delimiter=delimiter)

            return "\n".join(
                " | ".join(row) for row in reader
            )

    elif ext in {".py", ".txt", ".md", ".json"}:
        return file_path.read_text(
            encoding="utf-8-sig",
            errors="replace"
        )

    else:
        return ""


def main():
    if not DOWNLOAD_DIR.exists():
        print("Ошибка: папка downloads не найдена!")
        return

    files = [
        path for path in DOWNLOAD_DIR.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_FORMATS
    ]

    print(f"Найдено файлов для обработки: {len(files)}")

    materials = []
    errors = []

    for number, file_path in enumerate(files, start=1):
        print(
            f"\n[{number}/{len(files)}] "
            f"Обработка: {file_path.name}"
        )

        try:
            text = extract_text(file_path)

            materials.append({
                "filename": file_path.name,
                "path": str(file_path.relative_to(BASE_DIR)),
                "format": file_path.suffix.lower(),
                "text_length": len(text),
                "text": text
            })

            print(f"Извлечено символов: {len(text)}")

        except Exception as error:
            message = f"{file_path.name}: {error}"
            errors.append(message)
            print("Ошибка:", message)

    result = {
        "total_files": len(files),
        "processed_files": len(materials),
        "error_count": len(errors),
        "materials": materials,
        "errors": errors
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

    total_chars = sum(
        item["text_length"] for item in materials
    )

    print("\n" + "=" * 60)
    print("ИЗВЛЕЧЕНИЕ ТЕКСТА ЗАВЕРШЕНО")
    print(f"Найдено файлов: {len(files)}")
    print(f"Обработано файлов: {len(materials)}")
    print(f"Ошибок: {len(errors)}")
    print(f"Всего символов: {total_chars}")
    print(f"Результат: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
