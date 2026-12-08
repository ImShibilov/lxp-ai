
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent

DISCIPLINES_FILE = BASE_DIR / "disciplines.json"
OUTPUT_FILE = BASE_DIR / "all_topics.json"
REPORT_FILE = BASE_DIR / "topics_report.json"

BASE_URL = "https://newlxp.ru"


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def main():
    if not DISCIPLINES_FILE.exists():
        print("Ошибка: disciplines.json не найден!")
        return

    with open(DISCIPLINES_FILE, "r", encoding="utf-8") as file:
        disciplines = json.load(file)

    all_topics = []
    report = []

    print(f"Всего дисциплин: {len(disciplines)}")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BASE_DIR / "browser_data"),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        for number, discipline in enumerate(disciplines, start=1):
            name = discipline.get("name", "Без названия")
            url = discipline.get("url", "")

            print("\n" + "=" * 60)
            print(f"ДИСЦИПЛИНА {number}/{len(disciplines)}: {name}")

            result = {
                "discipline_number": number,
                "discipline_name": name,
                "discipline_url": url,
                "topics_count": 0,
                "topics": [],
                "errors": []
            }

            try:
                page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=60000
                )

                page.wait_for_timeout(2000)

                links = page.locator("a[href*='/topics/']")
                found = {}

                for i in range(links.count()):
                    link = links.nth(i)

                    try:
                        href = link.get_attribute("href")

                        if not href:
                            continue

                        full_url = (
                            BASE_URL + href
                            if href.startswith("/")
                            else href
                        )

                        topic_name = link.inner_text().strip()

                        if not topic_name:
                            topic_name = (
                                link.get_attribute("aria-label")
                                or link.get_attribute("title")
                                or "Без названия"
                            ).strip()

                        found[full_url] = {
                            "name": topic_name,
                            "url": full_url
                        }

                    except Exception as error:
                        result["errors"].append(str(error))

                result["topics"] = list(found.values())
                result["topics_count"] = len(found)

                for topic in result["topics"]:
                    all_topics.append({
                        "discipline_name": name,
                        "discipline_url": url,
                        "topic_name": topic["name"],
                        "topic_url": topic["url"]
                    })

                print(f"Найдено тем: {result['topics_count']}")

                for topic in result["topics"]:
                    print("  -", topic["name"])

            except Exception as error:
                message = str(error)
                result["errors"].append(message)
                print("Ошибка:", message)

            report.append(result)

            # Сохраняем результаты после каждой дисциплины
            save_json(OUTPUT_FILE, all_topics)
            save_json(REPORT_FILE, report)

        context.close()

    total_topics = sum(
        item["topics_count"] for item in report
    )

    total_errors = sum(
        len(item["errors"]) for item in report
    )

    print("\n" + "=" * 60)
    print("СБОР ТЕМ ЗАВЕРШЁН")
    print("=" * 60)
    print(f"Обработано дисциплин: {len(report)}")
    print(f"Найдено тем: {total_topics}")
    print(f"Ошибок: {total_errors}")
    print(f"Список тем: {OUTPUT_FILE}")
    print(f"Отчёт: {REPORT_FILE}")


if __name__ == "__main__":
    main()
