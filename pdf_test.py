from pypdf import PdfReader
from pathlib import Path

pdf_path = Path("downloads/Tema_1.1.pdf")

if not pdf_path.exists():
    print("PDF-файл не найден!")
else:
    reader = PdfReader(pdf_path)

    print("Количество страниц:", len(reader.pages))
    print("\n========== ТЕКСТ PDF ==========\n")

    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""

        print(f"\n--- СТРАНИЦА {number} ---\n")
        print(text)

        output_path = Path("downloads/Tema_1.1.txt")
    output_path.write_text(
        "\n".join(
            (page.extract_text() or "")
            for page in reader.pages
        ),
        encoding="utf-8"
    )

    print("\nТекст успешно сохранён!")
    print("Путь:", output_path.resolve())