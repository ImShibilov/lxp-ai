
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "projects_structure_report.json"

PROJECTS = [
    {
        "name": "Проектная деятельность (курсовой проект)",
        "url": "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/aa40bf57-ebff-4e87-90bc-0457c29a0512"
    },
    {
        "name": "Проектная деятельность (курсовые проекты)",
        "url": "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/11dd0b98-3904-470d-a7af-5cdbee49c0b6"
    }
]


def save_json(data):
    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def get_texts(locator, limit=100):
    try:
        return [
            text.strip()
            for text in locator.all_inner_texts()
            if text.strip()
        ][:limit]
    except Exception:
        return []


def inspect_page(page, project):
    result = {
        "name": project["name"],
        "url": project["url"],
        "final_url": "",
        "page_title": "",
        "headings": [],
        "buttons": [],
        "links": [],
        "text_preview": "",
        "errors": []
    }

    try:
        page.goto(
            project["url"],
            wait_until="domcontentloaded",
            timeout=60000
        )

        page.wait_for_timeout(3000)

        result["final_url"] = page.url
        result["page_title"] = page.title()

        result["headings"] = get_texts(
            page.locator("h1, h2, h3, h4"),
            100
        )

        result["buttons"] = get_texts(
            page.locator("button, [role='button']"),
            100
        )

        links = page.locator("a")

        for i in range(min(links.count(), 150)):
            link = links.nth(i)

            try:
                href = link.get_attribute("href")
                name = link.inner_text().strip()

                if href:
                    result["links"].append({
                        "name": name,
                        "href": href
                    })
            except Exception:
                continue

        try:
            result["text_preview"] = (
                page.locator("body").inner_text()[:6000]
            )
        except Exception:
            pass

    except Exception as error:
        result["errors"].append(str(error))

    return result


def main():
    report = []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BASE_DIR / "browser_data"),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        for number, project in enumerate(PROJECTS, start=1):
            print("\n" + "=" * 65)
            print(f"ПРОЕКТ {number}/{len(PROJECTS)}")
            print(project["name"])

            result = inspect_page(page, project)
            report.append(result)
            save_json(report)

            print("Заголовок страницы:", result["page_title"])
            print("Итоговый URL:", result["final_url"])
            print("Заголовков:", len(result["headings"]))
            print("Кнопок:", len(result["buttons"]))
            print("Ссылок:", len(result["links"]))

            if result["headings"]:
                print("\nЗаголовки:")
                for item in result["headings"]:
                    print(" -", item[:200])

            if result["buttons"]:
                print("\nКнопки:")
                for item in result["buttons"]:
                    print(" -", item[:150])

            print("\nТекст страницы:")
            print(result["text_preview"][:3000])

            if result["errors"]:
                print("\nОшибки:")
                for error in result["errors"]:
                    print(error)

        context.close()

    print("\n" + "=" * 65)
    print("ИССЛЕДОВАНИЕ ЗАВЕРШЕНО")
    print("Отчёт:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
