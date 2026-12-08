
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "download_button_dom_report.json"
OUTPUT_FILE = BASE_DIR / "download_button_details.txt"


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    results = data.get("results", [])

    lines = []
    count = 0

    for page in results:
        for button in page.get("buttons", []):
            count += 1

            lines.append("=" * 75)
            lines.append(f"ПРИМЕР {count}")
            lines.append(f"Дисциплина: {page.get('discipline')}")
            lines.append(f"Тема: {page.get('topic')}")
            lines.append(f"URL страницы: {page.get('url')}")
            lines.append("")
            lines.append("HTML КНОПКИ:")
            lines.append(button.get("outerHTML", ""))
            lines.append("")
            lines.append("РОДИТЕЛЬСКИЕ ЭЛЕМЕНТЫ:")

            for index, ancestor in enumerate(
                button.get("ancestors", []), 1
            ):
                lines.append(f"\nУРОВЕНЬ {index}")
                lines.append(f"Тег: {ancestor.get('tag')}")
                lines.append(f"Текст: {ancestor.get('text')}")
                lines.append(f"Класс: {ancestor.get('class')}")
                lines.append("HTML:")
                lines.append(ancestor.get("outerHTML", ""))

            lines.append("")

            if count >= 3:
                break

        if count >= 3:
            break

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write("\n".join(lines))

    print(f"Подготовлено примеров: {count}")
    print(f"Отчёт: {OUTPUT_FILE}")

    print("\nПервые 3 кнопки:")
    print("\n".join(lines[:35]))


if __name__ == "__main__":
    main()
