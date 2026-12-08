
import json
from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "download_button_dom_report.json"


def main():
    if not INPUT_FILE.exists():
        print(f"Файл не найден: {INPUT_FILE}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    results = data.get("results", [])

    class_stats = Counter()
    tag_stats = Counter()
    type_stats = Counter()

    print("=" * 75)
    print("АНАЛИЗ СТРУКТУРЫ КНОПОК СКАЧИВАНИЯ")
    print("=" * 75)

    for page_index, page in enumerate(results, 1):
        buttons = page.get("buttons", [])

        print()
        print("#" * 75)
        print(f"СТРАНИЦА {page_index}")
        print(f"Дисциплина: {page.get('discipline')}")
        print(f"Тема: {page.get('topic')}")
        print(f"HTTP: {page.get('status')}")
        print(f"Кнопок: {len(buttons)}")
        print("#" * 75)

        for button_index, button in enumerate(buttons, 1):
            tag = button.get("tag", "")
            css_class = button.get("class", "")
            button_type = button.get("type", "")

            tag_stats[tag] += 1
            type_stats[button_type or "[не указан]"] += 1

            for css in css_class.split():
                class_stats[css] += 1

            print()
            print(f"КНОПКА {button_index}")
            print(f"Тег: {tag}")
            print(f"Текст: {button.get('text')}")
            print(f"Class: {css_class}")
            print(f"Type: {button_type}")
            print(f"Role: {button.get('role')}")
            print(f"Href: {button.get('href')}")
            print(f"Download: {button.get('download')}")

            print("\nHTML КНОПКИ:")
            print(button.get("outerHTML", "")[:1800])

            print("\nРОДИТЕЛЬСКИЕ ЭЛЕМЕНТЫ:")

            for ancestor_index, ancestor in enumerate(
                button.get("ancestors", []),
                1
            ):
                print(f"\n  УРОВЕНЬ {ancestor_index}")
                print(f"  Тег: {ancestor.get('tag')}")
                print(f"  Текст: {ancestor.get('text')}")
                print(f"  Class: {ancestor.get('class')}")
                print(f"  Role: {ancestor.get('role')}")
                print(f"  Type: {ancestor.get('type')}")
                print(f"  Href: {ancestor.get('href')}")
                print("  HTML:")
                print(
                    "  " + ancestor.get("outerHTML", "")[:1800]
                )

    print()
    print("=" * 75)
    print("ОБЩАЯ СТАТИСТИКА")
    print("=" * 75)

    print("\nТеги:")
    for name, count in tag_stats.most_common():
        print(f"  {name}: {count}")

    print("\nCSS-классы:")
    for name, count in class_stats.most_common(20):
        print(f"  {name}: {count}")

    print("\nТипы кнопок:")
    for name, count in type_stats.most_common():
        print(f"  {name}: {count}")

    print("\nАнализ завершён.")


if __name__ == "__main__":
    main()
