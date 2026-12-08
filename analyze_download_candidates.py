
import json
import re
from pathlib import Path
from collections import Counter, defaultdict
from urllib.parse import urlsplit, urlunsplit

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "topic_structure_full_report.json"
OUTPUT_FILE = BASE_DIR / "download_candidates_analysis.json"

TOP_LIMIT = 50


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def sanitize_url(url):
    """Удаляем query и fragment: там могут находиться временные токены."""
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


def get_extension(url):
    if not url:
        return "[нет URL]"

    path = urlsplit(url).path.lower()
    match = re.search(r"\.([a-z0-9]{1,8})$", path)

    return f".{match.group(1)}" if match else "[без расширения]"


def clean_text(value):
    if value is None:
        return ""

    return re.sub(r"\s+", " ", str(value)).strip()


def get_candidate_text(item):
    fields = [
        item.get("text"),
        item.get("aria_label"),
        item.get("title"),
        item.get("name"),
        item.get("outerHTML"),
    ]

    return " ".join(clean_text(x) for x in fields if x)


def get_element_type(item):
    return (
        item.get("tag")
        or item.get("element")
        or item.get("type")
        or "[неизвестно]"
    )


def get_classes(item):
    value = item.get("class", "")

    if isinstance(value, list):
        return value

    if isinstance(value, str):
        return value.split()

    return []


def extract_pages(data):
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


def main():
    if not INPUT_FILE.exists():
        print(f"ОШИБКА: не найден файл {INPUT_FILE}")
        return

    data = load_json(INPUT_FILE)
    pages = extract_pages(data)

    print("=" * 65)
    print("АНАЛИЗ ПОТЕНЦИАЛЬНЫХ СКАЧИВАНИЙ")
    print("=" * 65)
    print(f"Страниц в отчёте: {len(pages)}")

    extension_stats = Counter()
    element_stats = Counter()
    text_stats = Counter()
    class_stats = Counter()
    discipline_stats = Counter()

    unique_urls = set()
    candidates_without_url = 0
    total_candidates = 0

    examples_by_extension = defaultdict(list)
    examples_by_element = defaultdict(list)
    shortlist = []

    for page in pages:
        candidates = page.get("download_candidates", [])

        if not isinstance(candidates, list):
            continue

        discipline = clean_text(
            page.get("discipline_name", "[неизвестная дисциплина]")
        )

        topic = clean_text(
            page.get("topic_name", "[неизвестная тема]")
        )

        topic_url = sanitize_url(
            page.get("topic_url") or page.get("url") or ""
        )

        for item in candidates:
            if not isinstance(item, dict):
                continue

            total_candidates += 1

            raw_url = (
                item.get("href")
                or item.get("url")
                or item.get("download")
                or ""
            )

            safe_url = sanitize_url(raw_url)

            if safe_url:
                unique_urls.add(safe_url)
            else:
                candidates_without_url += 1

            extension = get_extension(safe_url)
            element_type = get_element_type(item)
            candidate_text = get_candidate_text(item)

            extension_stats[extension] += 1
            element_stats[element_type] += 1
            discipline_stats[discipline] += 1

            for word in (
                "скачать",
                "файл",
                "материал",
                "загрузить",
                "открыть",
                "download",
                "pdf",
                "лекция",
                "презентация",
                "задание",
                "ресурс",
            ):
                if word in candidate_text.lower():
                    text_stats[word] += 1

            for css_class in get_classes(item):
                class_stats[css_class] += 1

            example = {
                "discipline": discipline,
                "topic": topic,
                "topic_url": topic_url,
                "element_type": element_type,
                "text": clean_text(item.get("text"))[:250],
                "aria_label": clean_text(item.get("aria_label"))[:150],
                "title": clean_text(item.get("title"))[:150],
                "href": safe_url,
                "extension": extension,
                "class": get_classes(item),
                "download_attribute": item.get("download"),
                "role": item.get("role"),
                "data_testid": item.get("data-testid"),
            }

            if len(examples_by_extension[extension]) < 5:
                examples_by_extension[extension].append(example)

            if len(examples_by_element[element_type]) < 5:
                examples_by_element[element_type].append(example)

            if len(shortlist) < TOP_LIMIT:
                shortlist.append(example)

    report = {
        "summary": {
            "pages_analyzed": len(pages),
            "total_candidates": total_candidates,
            "unique_urls": len(unique_urls),
            "candidates_without_url": candidates_without_url,
            "disciplines": len(discipline_stats),
        },
        "by_extension": dict(extension_stats.most_common()),
        "by_element_type": dict(element_stats.most_common()),
        "by_text_keyword": dict(text_stats.most_common()),
        "by_css_class": dict(class_stats.most_common(100)),
        "by_discipline": dict(discipline_stats.most_common()),
        "examples_by_extension": dict(examples_by_extension),
        "examples_by_element_type": dict(examples_by_element),
        "shortlist": shortlist,
    }

    save_json(OUTPUT_FILE, report)

    print()
    print("========== ИТОГИ ==========")
    print(f"Всего кандидатов: {total_candidates}")
    print(f"Уникальных URL: {len(unique_urls)}")
    print(f"Без URL: {candidates_without_url}")

    print()
    print("ПО РАСШИРЕНИЯМ:")
    for name, count in extension_stats.most_common():
        print(f"  {name}: {count}")

    print()
    print("ПО ТИПАМ ЭЛЕМЕНТОВ:")
    for name, count in element_stats.most_common():
        print(f"  {name}: {count}")

    print()
    print("ЧАСТЫЕ СЛОВА:")
    for name, count in text_stats.most_common():
        print(f"  {name}: {count}")

    print()
    print("ПО ДИСЦИПЛИНАМ:")
    for name, count in discipline_stats.most_common():
        print(f"  {name}: {count}")

    print()
    print("Анализ завершён.")
    print(f"Отчёт сохранён: {OUTPUT_FILE}")
    print("Параметры query и fragment URL в отчёт не записывались.")


if __name__ == "__main__":
    main()
