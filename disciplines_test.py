
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / "browser_data"
OUTPUT_FILE = BASE_DIR / "disciplines.json"

DISCIPLINES_URL = (
    "https://newlxp.ru/education/"
    "04329772-ff8b-4123-a65b-298e1fa799fb/"
    "disciplines"
)


def main():
    disciplines = {}

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        print("Открываем список дисциплин...")

        page.goto(
            DISCIPLINES_URL,
            wait_until="domcontentloaded",
            timeout=60000
        )

        page.wait_for_timeout(4000)

        print("Страница:", page.url)
        print("Заголовок:", page.title())

        # Собираем ссылки на дисциплины
        links = page.locator("a[href*='/disciplines/']")

        for i in range(links.count()):
            link = links.nth(i)

            try:
                href = link.get_attribute("href")

                if not href:
                    continue

                parts = href.rstrip("/").split("/")

                # Нужна ссылка непосредственно на дисциплину
                if len(parts) < 5:
                    continue

                if parts[-2] != "disciplines":
                    continue

                name = link.inner_text().strip()

                if not name:
                    name = (
                        link.get_attribute("aria-label")
                        or link.get_attribute("title")
                        or ""
                    ).strip()

                if not name:
                    continue

                full_url = (
                    "https://newlxp.ru" + href
                    if href.startswith("/")
                    else href
                )

                disciplines[full_url] = {
                    "name": name,
                    "url": full_url
                }

            except Exception as error:
                print("Ошибка чтения ссылки:", error)

        result = list(disciplines.values())

        # Сохраняем результат
        with open(
            OUTPUT_FILE,
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                result,
                file,
                ensure_ascii=False,
                indent=4
            )

        print("\n" + "=" * 55)
        print("НАЙДЕННЫЕ ДИСЦИПЛИНЫ")
        print("=" * 55)

        for number, item in enumerate(result, start=1):
            print(f"{number}. {item['name']}")
            print(f"   {item['url']}")

        print("\nВсего дисциплин:", len(result))
        print("Список сохранён:", OUTPUT_FILE)

        context.close()


if __name__ == "__main__":
    main()
