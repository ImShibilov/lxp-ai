
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "topic_structure_full_report.json"
OUTPUT_FILE = BASE_DIR / "download_button_dom_report.json"

BROWSER_DIR = BASE_DIR / "browser_data"

BASE_URL = "https://newlxp.ru"

MAX_PAGES = 12


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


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


def safe_url(url):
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

    # Удаляем query-параметры из URL в HTML.
    html = re.sub(
        r'((?:href|src)\s*=\s*["\'])([^"\']+)(["\'])',
        lambda m: m.group(1) + safe_url(m.group(2)) + m.group(3),
        html,
        flags=re.IGNORECASE
    )

    return html[:5000]


def find_target_pages(pages):
    selected = []
    seen = set()

    for page in pages:
        candidates = page.get("download_candidates", [])

        if not isinstance(candidates, list):
            continue

        has_download_button = any(
            isinstance(item, dict)
            and "скачать файл" in str(item.get("text", "")).lower()
            for item in candidates
        )

        if not has_download_button:
            continue

        topic_url = page.get("topic_url") or page.get("url")

        if not topic_url:
            continue

        full_url = urljoin(BASE_URL, topic_url)

        if full_url in seen:
            continue

        seen.add(full_url)
        selected.append({
            "discipline": page.get("discipline_name"),
            "topic": page.get("topic_name"),
            "url": full_url,
        })

        if len(selected) >= MAX_PAGES:
            break

    return selected


def main():
    if not INPUT_FILE.exists():
        print(f"Не найден файл: {INPUT_FILE}")
        return

    pages = get_pages(load_json(INPUT_FILE))
    targets = find_target_pages(pages)

    print("=" * 65)
    print("ИССЛЕДОВАНИЕ DOM КНОПОК СКАЧИВАНИЯ")
    print("=" * 65)
    print(f"Найдено страниц для проверки: {len(targets)}")

    results = []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True,
        )

        page = context.pages[0] if context.pages else context.new_page()

        for index, target in enumerate(targets, 1):
            print()
            print("-" * 65)
            print(f"СТРАНИЦА {index}/{len(targets)}")
            print(f"Дисциплина: {target['discipline']}")
            print(f"Тема: {target['topic']}")

            result = {
                **target,
                "status": "unknown",
                "buttons": [],
            }

            try:
                response = page.goto(
                    target["url"],
                    wait_until="domcontentloaded",
                    timeout=40000
                )

                page.wait_for_timeout(1000)

                result["status"] = (
                    response.status if response else None
                )

                # Ищем кнопки и элементы с role=button,
                # содержащие текст «Скачать файл».
                elements = page.locator(
                    "button, [role='button']"
                ).filter(has_text=re.compile(
                    r"скачать\s+файл",
                    re.IGNORECASE
                ))

                count = elements.count()

                print(f"Найдено подходящих элементов: {count}")

                for button_index in range(count):
                    button = elements.nth(button_index)

                    details = button.evaluate("""
                    element => {
                        const ancestors = [];
                        let current = element;

                        for (let i = 0; i < 5 && current; i++) {
                            ancestors.push({
                                tag: current.tagName,
                                text: (current.innerText || '')
                                    .trim()
                                    .slice(0, 500),
                                class: current.className?.toString() || '',
                                role: current.getAttribute('role'),
                                type: current.getAttribute('type'),
                                href: current.getAttribute('href'),
                                download: current.getAttribute('download'),
                                outerHTML: current.outerHTML
                            });

                            current = current.parentElement;
                        }

                        return {
                            text: (element.innerText || '').trim(),
                            tag: element.tagName,
                            class: element.className?.toString() || '',
                            role: element.getAttribute('role'),
                            type: element.getAttribute('type'),
                            href: element.getAttribute('href'),
                            download: element.getAttribute('download'),
                            outerHTML: element.outerHTML,
                            ancestors
                        };
                    }
                    """)

                    details["href"] = safe_url(details.get("href"))
                    details["outerHTML"] = sanitize_html(
                        details.get("outerHTML")
                    )

                    for ancestor in details.get("ancestors", []):
                        ancestor["href"] = safe_url(
                            ancestor.get("href")
                        )
                        ancestor["outerHTML"] = sanitize_html(
                            ancestor.get("outerHTML")
                        )

                    result["buttons"].append(details)

                    print(f"  Кнопка {button_index + 1}:")
                    print(f"    Текст: {details['text']}")
                    print(f"    Тег: {details['tag']}")
                    print(f"    Class: {details['class']}")
                    print(f"    Type: {details['type']}")
                    print(f"    URL: {details['href']}")

            except PlaywrightTimeoutError:
                result["status"] = "timeout"
                print("Тайм-аут загрузки страницы.")

            except Exception as error:
                result["status"] = "error"
                result["error"] = str(error)[:500]
                print(f"Ошибка: {error}")

            results.append(result)

            # Сохраняем прогресс после каждой страницы.
            save_json(OUTPUT_FILE, {
                "pages_checked": len(results),
                "results": results,
            })

        context.close()

    total_buttons = sum(
        len(item["buttons"])
        for item in results
    )

    print()
    print("=" * 65)
    print("ИССЛЕДОВАНИЕ ЗАВЕРШЕНО")
    print("=" * 65)
    print(f"Проверено страниц: {len(results)}")
    print(f"Найдено кнопок скачивания: {total_buttons}")
    print(f"Отчёт: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()