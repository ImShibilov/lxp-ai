
import json
import re
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlsplit, urlunsplit

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "topic_structure_full_report.json"

MAX_PER_GROUP = 8


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def sanitize_url(url):
    if not url:
        return ""

    try:
        parts = urlsplit(str(url))
        return urlunsplit((
            parts.scheme,
            parts.netloc,
            parts.path,
            "",
            ""
        ))
    except Exception:
        return ""


def sanitize_html(html):
    if not html:
        return ""

    html = str(html)

    # Убираем query-параметры из URL в HTML.
    pattern = r'''((?:href|src)\s*=\s*["'])([^"']+)(["'])'''

    def replace_url(match):
        return (
            match.group(1)
            + sanitize_url(match.group(2))
            + match.group(3)
        )

    html = re.sub(
        pattern,
        replace_url,
        html,
        flags=re.IGNORECASE
    )

    return html[:1200]


def get_pages(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("pages", "results", "records", "items"):
            if isinstance(data.get(key), list):
                return data[key]

        return [
            value for value in data.values()
            if isinstance(value, dict)
        ]

    return []


def get_url(item):
    return (
        item.get("href")
        or item.get("url")
        or item.get("download")
        or ""
    )


def main():
    if not INPUT_FILE.exists():
        print(f"Не найден файл: {INPUT_FILE}")
        return

    pages = get_pages(load_json(INPUT_FILE))

    groups = defaultdict(list)

    for page in pages:
        candidates = page.get("download_candidates", [])

        if not isinstance(candidates, list):
            continue

        for item in candidates:
            if not isinstance(item, dict):
                continue

            url = sanitize_url(get_url(item))
            element_type = (
                item.get("tag")
                or item.get("element")
                or item.get("type")
                or "[неизвестно]"
            )

            group = (
                "БЕЗ URL"
                if not url
                else f"С URL / {element_type}"
            )

            if len(groups[group]) >= MAX_PER_GROUP:
                continue

            groups[group].append({
                "discipline": page.get("discipline_name"),
                "topic": page.get("topic_name"),
                "element_type": element_type,
                "text": item.get("text"),
                "aria_label": item.get("aria_label"),
                "title": item.get("title"),
                "role": item.get("role"),
                "type": item.get("type"),
                "class": item.get("class"),
                "data-testid": item.get("data-testid"),
                "href": url,
                "download": item.get("download"),
                "outerHTML": sanitize_html(item.get("outerHTML")),
            })

    print("=" * 70)
    print("ПРИМЕРЫ ЭЛЕМЕНТОВ СКАЧИВАНИЯ")
    print("=" * 70)

    for group_name, examples in groups.items():
        print()
        print("#" * 70)
        print(f"{group_name} — примеров: {len(examples)}")
        print("#" * 70)

        for index, item in enumerate(examples, 1):
            print()
            print(f"ПРИМЕР {index}")
            print(f"Дисциплина: {item['discipline']}")
            print(f"Тема: {item['topic']}")
            print(f"Элемент: {item['element_type']}")
            print(f"Текст: {item['text']}")
            print(f"ARIA: {item['aria_label']}")
            print(f"Title: {item['title']}")
            print(f"Role: {item['role']}")
            print(f"Type: {item['type']}")
            print(f"Class: {item['class']}")
            print(f"Data-testid: {item['data-testid']}")
            print(f"URL: {item['href']}")
            print(f"Download: {item['download']}")

            if item["outerHTML"]:
                print(f"HTML: {item['outerHTML']}")

    print()
    print("=" * 70)
    print("ИССЛЕДОВАНИЕ ЗАВЕРШЕНО")
    print("=" * 70)


if __name__ == "__main__":
    main()
