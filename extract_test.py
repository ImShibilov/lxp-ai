import os
import csv
from pypdf import PdfReader
from pptx import Presentation


def extract_text(file_path):
    extension = os.path.splitext(file_path)[1].lower()

    if extension == ".pdf":
        reader = PdfReader(file_path)
        return "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    elif extension == ".pptx":
        presentation = Presentation(file_path)
        result = []

        for slide in presentation.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    result.append(shape.text)

        return "\n".join(result)

    elif extension == ".csv":
        result = []

        with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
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

            for row in reader:
                result.append(" | ".join(row))

        return "\n".join(result)

    elif extension in [".py", ".txt", ".md", ".json"]:
        with open(file_path, "r", encoding="utf-8-sig") as file:
            return file.read()

    else:
        return f"Неподдерживаемый формат: {extension}"


file_path = "downloads/Tema_1.1.txt"

text = extract_text(file_path)

print("Файл:", file_path)
print("Количество символов:", len(text))
print("\n========== ИЗВЛЕЧЁННЫЙ ТЕКСТ ==========\n")
print(text)
