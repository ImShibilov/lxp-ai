
import json
import re
import hashlib
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit, urljoin

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "all_topics.json"
OUTPUT_FILE = BASE_DIR / "site_file_inventory.json"
BROWSER_DIR = BASE_DIR / "browser_data"

BASE_URL = "https://newlxp.ru"
PAUSE_MS = 1000


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def get_extension(filename):
    match = re.search(r"\.([a-zA-Z0-9]{1,10})$", filename or "")
    return f".{match.group(1).lower()}" if match else "[без расширения]"


def fingerprint_url(url):
    """
    Создаём отпечаток адреса без query и fragment.
    Сам адрес в отчёт не записываем.
    """
    if not url:
        return ""

    parts = urlsplit(url)
    safe_address = f"{parts.scheme}://{parts.netloc}{parts.path}"

    return hashlib.sha256(
        safe_address.encode("utf-8")
    ).hexdigest()


def main():
    if not INPUT_FILE.exists():
        print(f"Не найден файл: {INPUT_FILE}")
        return

    topics = load_json(INPUT_FILE)

    if not isinstance(topics, list):
        print("ОШИБКА: all_topics.json должен содержать список.")
        return

    # Убираем только полностью одинаковые URL.
    unique_topics = []
    seen_urls = set()

    for topic in topics:
        topic_url = topic.get("topic_url")

        if not topic_url:
            continue

        full_url = urljoin(BASE_URL, topic_url)

        if full_url in seen_urls:
            continue

        seen_urls.add(full_url)

        unique_topics.append({
            "discipline_name": topic.get("discipline_name", ""),
            "discipline_url": topic.get("discipline_url", ""),
            "topic_name": topic.get("topic_name", ""),
            "topic_url": full_url,
        })

    print("=" * 65)
    print("СКАНИРОВАНИЕ ФАЙЛОВ В NEW LXP")
    print("=" * 65)
    print(f"Всего уникальных тем: {len(unique_topics)}")

    records = []
    processed_urls = set()

    if OUTPUT_FILE.exists():
        old_data = load_json(OUTPUT_FILE)
        records = old_data.get("files", [])
        processed_urls = set(old_data.get("processed_topic_urls", []))

        print(f"Уже просканировано ранее: {len(processed_urls)}")

    extension_stats = Counter()
    discipline_stats = Counter()

    for index, topic in enumerate(unique_topics, 1):
        topic_url = topic["topic_url"]

        if topic_url in processed_urls:
            continue

        print()
        print(f"[{index}/{len(unique_topics)}] {topic['topic_name']}")
        print(f"Дисциплина: {topic['discipline_name']}")

        try:
            response = page.goto(
                topic_url,
                wait_until="domcontentloaded",
                timeout=40000
            )

            page.wait_for_timeout(PAUSE_MS)

            status = response.status if response else None

            # Извлекаем только имена и отпечатки адресов.
            found_files = page.locator(
                "[data-editor-file-url]"
            ).evaluate_all("""
                elements => elements.map(element => ({
                    url: element.getAttribute('data-editor-file-url') || '',
                    filename: element.getAttribute('data-editor-file-name') || ''
                }))
            """)

            page_file_count = 0

            for item in found_files:
                raw_url = item.get("url", "")
                filename = item.get("filename", "").strip()

                if not raw_url:
                    continue

                extension = get_extension(filename)

                record = {
                    "discipline_name": topic["discipline_name"],
                    "discipline_url": topic["discipline_url"],
                    "topic_name": topic["topic_name"],
                    "topic_url": topic_url,
                    "filename": filename,
                    "extension": extension,
                    "url_fingerprint": fingerprint_url(raw_url),
                    "url_domain": urlsplit(raw_url).netloc,
                }

                records.append(record)
                extension_stats[extension] += 1
                discipline_stats[topic["discipline_name"]] += 1
                page_file_count += 1

            print(f"HTTP: {status}")
            print(f"Найдено файловых блоков: {page_file_count}")

            processed_urls.add(topic_url)

            save_json(OUTPUT_FILE, {
                "total_topics": len(unique_topics),
                "processed_topics": len(processed_urls),
                "files": records,
                "processed_topic_urls": sorted(processed_urls),
            })

        except Exception as error:
            print(f"Ошибка: {str(error)[:250]}")

    # Итоговая статистика по всему отчёту.
    extension_stats = Counter(
        item["extension"] for item in records
    )

    discipline_stats = Counter(
        item["discipline_name"] for item in records
    )

    unique_fingerprints = {
        item["url_fingerprint"]
        for item in records
        if item["url_fingerprint"]
    }

    print()
    print("=" * 65)
    print("СКАНИРОВАНИЕ ЗАВЕРШЕНО")
    print("=" * 65)
    print(f"Обработано тем: {len(processed_urls)}/{len(unique_topics)}")
    print(f"Всего файловых блоков: {len(records)}")
    print(f"Уникальных адресов файлов: {len(unique_fingerprints)}")

    print()
    print("ПО РАСШИРЕНИЯМ:")
    for extension, count in extension_stats.most_common():
        print(f"  {extension}: {count}")

    print()
    print("ПО ДИСЦИПЛИНАМ:")
    for discipline, count in discipline_stats.most_common():
        print(f"  {discipline}: {count}")

    print()
    print(f"Отчёт: {OUTPUT_FILE}")
    print("Сами URL файлов в отчёт не записываются.")


if __name__ == "__main__":
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True,
        )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            main()
        finally:
            context.close()
