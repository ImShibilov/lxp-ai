
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright


# ============================================================
# LXP AI — ПОЛНОЕ ИССЛЕДОВАНИЕ СТРУКТУРЫ УЧЕБНЫХ СТРАНИЦ
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "all_topics.json"

OUTPUT_FILE = (
    BASE_DIR / "topic_structure_full_report.json"
)

BROWSER_DIR = BASE_DIR / "browser_data"

PAGE_TIMEOUT = 60000
WAIT_AFTER_LOAD_MS = 1500

DOWNLOAD_KEYWORDS = (
    "скач",
    "download",
    "файл",
    "материал",
    "презентац",
    "документ",
    "pdf",
    "ppt",
    "csv",
    "xlsx",
    "docx",
)


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================

def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = path.with_suffix(
        path.suffix + ".tmp"
    )

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    temp_path.replace(path)


def load_json(path):
    if not path.exists():
        return None

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def is_download_candidate(item):
    values = [
        item.get("text", ""),
        item.get("aria_label", ""),
        item.get("title", ""),
        item.get("href", ""),
        item.get("download", ""),
    ]

    combined = " ".join(values).lower()

    if any(word in combined for word in DOWNLOAD_KEYWORDS):
        return True

    # Проверяем расширения файлов в ссылках.
    extensions = (
        ".pdf", ".ppt", ".pptx",
        ".doc", ".docx", ".xls", ".xlsx",
        ".csv", ".txt", ".zip",
        ".py", ".json", ".md"
    )

    parsed = urlparse(item.get("href", ""))

    if parsed.path.lower().endswith(extensions):
        return True

    if item.get("download"):
        return True

    return False


def safe_inner_text(locator):
    try:
        return locator.inner_text(timeout=3000).strip()
    except Exception:
        return ""


def get_attribute(locator, name):
    try:
        return locator.get_attribute(name, timeout=2000) or ""
    except Exception:
        return ""


# ============================================================
# ИССЛЕДОВАНИЕ ИНТЕРАКТИВНЫХ ЭЛЕМЕНТОВ
# ============================================================

def inspect_elements(page):
    result = {
        "buttons": [],
        "links": [],
        "inputs": [],
        "iframes": [],
        "download_candidates": [],
    }

    # --------------------------------------------------------
    # КНОПКИ
    # --------------------------------------------------------

    buttons = page.locator(
        "button, [role='button']"
    )

    for index in range(buttons.count()):
        element = buttons.nth(index)

        try:
            item = {
                "index": index,
                "tag": element.evaluate(
                    "(el) => el.tagName.toLowerCase()"
                ),
                "text": safe_inner_text(element),
                "aria_label": get_attribute(
                    element, "aria-label"
                ),
                "title": get_attribute(
                    element, "title"
                ),
                "role": get_attribute(
                    element, "role"
                ),
                "type": get_attribute(
                    element, "type"
                ),
                "class": get_attribute(
                    element, "class"
                ),
                "data_testid": get_attribute(
                    element, "data-testid"
                ),
                "href": get_attribute(
                    element, "href"
                ),
                "download": get_attribute(
                    element, "download"
                ),
                "outer_html": element.evaluate(
                    "(el) => el.outerHTML"
                )[:1500],
            }

            result["buttons"].append(item)

            if is_download_candidate(item):
                result["download_candidates"].append({
                    "element_type": "button",
                    **item
                })

        except Exception as error:
            result["buttons"].append({
                "index": index,
                "error": str(error)
            })

    # --------------------------------------------------------
    # ССЫЛКИ
    # --------------------------------------------------------

    links = page.locator("a")

    for index in range(links.count()):
        element = links.nth(index)

        try:
            item = {
                "index": index,
                "text": safe_inner_text(element),
                "href": get_attribute(
                    element, "href"
                ),
                "title": get_attribute(
                    element, "title"
                ),
                "aria_label": get_attribute(
                    element, "aria-label"
                ),
                "download": get_attribute(
                    element, "download"
                ),
                "target": get_attribute(
                    element, "target"
                ),
                "class": get_attribute(
                    element, "class"
                ),
                "outer_html": element.evaluate(
                    "(el) => el.outerHTML"
                )[:1500],
            }

            result["links"].append(item)

            if is_download_candidate(item):
                result["download_candidates"].append({
                    "element_type": "link",
                    **item
                })

        except Exception as error:
            result["links"].append({
                "index": index,
                "error": str(error)
            })

    # --------------------------------------------------------
    # INPUT ЭЛЕМЕНТЫ
    # --------------------------------------------------------

    inputs = page.locator(
        "input[type='button'], "
        "input[type='submit'], "
        "input[type='file']"
    )

    for index in range(inputs.count()):
        element = inputs.nth(index)

        try:
            result["inputs"].append({
                "index": index,
                "type": get_attribute(
                    element, "type"
                ),
                "value": get_attribute(
                    element, "value"
                ),
                "name": get_attribute(
                    element, "name"
                ),
                "aria_label": get_attribute(
                    element, "aria-label"
                ),
                "outer_html": element.evaluate(
                    "(el) => el.outerHTML"
                )[:1500],
            })

        except Exception:
            continue

    # --------------------------------------------------------
    # IFRAME
    # --------------------------------------------------------

    frames = page.locator("iframe")

    for index in range(frames.count()):
        element = frames.nth(index)

        try:
            result["iframes"].append({
                "index": index,
                "src": get_attribute(
                    element, "src"
                ),
                "title": get_attribute(
                    element, "title"
                ),
                "name": get_attribute(
                    element, "name"
                ),
            })

        except Exception:
            continue

    return result


# ============================================================
# ОСНОВНАЯ ПРОГРАММА
# ============================================================

def main():
    if not INPUT_FILE.exists():
        print("ОШИБКА: all_topics.json не найден!")
        return

    all_topics = load_json(INPUT_FILE)

    if not isinstance(all_topics, list):
        print("ОШИБКА: неправильный формат all_topics.json")
        return

    print("=" * 65)
    print("LXP AI — ПОЛНОЕ ИССЛЕДОВАНИЕ УЧЕБНЫХ СТРАНИЦ")
    print("=" * 65)

    print("Всего тем в исходном списке:", len(all_topics))

    # Убираем только повторные записи с одинаковым URL темы.
    # Одинаковые названия с разными URL сохраняются.
    unique_topics = []
    seen_urls = set()

    for topic in all_topics:
        url = topic.get("topic_url", "").strip()

        if not url or url in seen_urls:
            continue

        seen_urls.add(url)
        unique_topics.append(topic)

    print("Уникальных страниц для проверки:", len(unique_topics))

    # --------------------------------------------------------
    # ВОЗМОЖНОСТЬ ПРОДОЛЖИТЬ ПРЕРВАННОЕ ИССЛЕДОВАНИЕ
    # --------------------------------------------------------

    report_by_url = {}

    existing_report = load_json(OUTPUT_FILE)

    if isinstance(existing_report, list):
        for item in existing_report:
            url = item.get("topic_url")

            if url:
                report_by_url[url] = item

    completed_urls = {
        url
        for url, item in report_by_url.items()
        if item.get("scan_completed") is True
    }

    print(
        "Уже успешно исследовано:",
        len(completed_urls)
    )

    remaining = [
        topic
        for topic in unique_topics
        if topic.get("topic_url") not in completed_urls
    ]

    print("Осталось проверить:", len(remaining))

    if not remaining:
        print("\nВсе страницы уже исследованы.")
        return

    # --------------------------------------------------------
    # PLAYWRIGHT
    # --------------------------------------------------------

    with sync_playwright() as p:

        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        try:
            for number, topic in enumerate(
                remaining,
                start=1
            ):

                discipline = topic.get(
                    "discipline_name",
                    "Без названия"
                )

                topic_name = topic.get(
                    "topic_name",
                    "Без названия"
                )

                topic_url = topic.get(
                    "topic_url",
                    ""
                )

                print("\n" + "=" * 65)

                print(
                    f"СТРАНИЦА {number}/{len(remaining)}"
                )

                print("Дисциплина:", discipline)
                print("Тема:", topic_name)

                result = {
                    "discipline_name": discipline,
                    "discipline_url": topic.get(
                        "discipline_url", ""
                    ),
                    "topic_name": topic_name,
                    "topic_url": topic_url,
                    "page_title": "",
                    "page_url_after_load": "",
                    "headings": [],
                    "buttons": [],
                    "links": [],
                    "inputs": [],
                    "iframes": [],
                    "download_candidates": [],
                    "text_preview": "",
                    "errors": [],
                    "scan_completed": False,
                }

                try:
                    response = page.goto(
                        topic_url,
                        wait_until="domcontentloaded",
                        timeout=PAGE_TIMEOUT
                    )

                    page.wait_for_timeout(
                        WAIT_AFTER_LOAD_MS
                    )

                    result["page_title"] = page.title()

                    result["page_url_after_load"] = page.url

                    result["http_status"] = (
                        response.status if response else None
                    )

                    result["headings"] = [
                        text.strip()
                        for text in page.locator(
                            "h1, h2, h3"
                        ).all_inner_texts()
                        if text.strip()
                    ]

                    elements = inspect_elements(page)

                    result.update(elements)

                    try:
                        result["text_preview"] = (
                            page.locator("body").inner_text()[:3000]
                        )
                    except Exception:
                        pass

                    result["scan_completed"] = True

                    print(
                        "Заголовков:",
                        len(result["headings"])
                    )

                    print(
                        "Кнопок:",
                        len(result["buttons"])
                    )

                    print(
                        "Ссылок:",
                        len(result["links"])
                    )

                    print(
                        "Кандидатов на скачивание:",
                        len(result["download_candidates"])
                    )

                    if result["download_candidates"]:
                        for item in result[
                            "download_candidates"
                        ][:10]:

                            label = (
                                item.get("text")
                                or item.get("aria_label")
                                or item.get("title")
                                or item.get("href")
                                or "Без подписи"
                            )

                            print("  Кандидат:", label[:120])

                except Exception as error:
                    message = str(error)

                    result["errors"].append(message)

                    print("ОШИБКА:", message)

                report_by_url[topic_url] = result

                # Сохраняем после каждой страницы.
                # Если процесс прервётся, можно будет продолжить.
                save_json(
                    OUTPUT_FILE,
                    list(report_by_url.values())
                )

        finally:
            context.close()

    # --------------------------------------------------------
    # ИТОГОВАЯ СТАТИСТИКА
    # --------------------------------------------------------

    report = list(report_by_url.values())

    successful = sum(
        1
        for item in report
        if item.get("scan_completed")
    )

    total_errors = sum(
        len(item.get("errors", []))
        for item in report
    )

    total_buttons = sum(
        len(item.get("buttons", []))
        for item in report
    )

    total_links = sum(
        len(item.get("links", []))
        for item in report
    )

    total_candidates = sum(
        len(item.get("download_candidates", []))
        for item in report
    )

    print("\n" + "=" * 65)
    print("ИССЛЕДОВАНИЕ ЗАВЕРШЕНО")
    print("=" * 65)

    print("Всего страниц в отчёте:", len(report))
    print("Успешно исследовано:", successful)
    print("Ошибок:", total_errors)
    print("Найдено кнопок:", total_buttons)
    print("Найдено ссылок:", total_links)

    print(
        "Найдено потенциальных элементов скачивания:",
        total_candidates
    )

    print("Отчёт:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
