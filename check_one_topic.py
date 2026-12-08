from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/dc0d622e-24d8-4cd8-a7fd-02f1fa8a99903/topics/43c7caac-78cd-4f49-b220-c9f5a68c9591"

FILENAME = "Презентация_учебная_практика_задание_3_курс_осень_.pdf"

BASE_DIR = Path(__file__).resolve().parent

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(BASE_DIR / "browser_data"),
        headless=False,
        accept_downloads=True
    )

    page = context.new_page()

    try:
        page.goto(
            URL,
            wait_until="domcontentloaded",
            timeout=60000
        )

        page.wait_for_timeout(5000)

        print("\nПРОВЕРКА PLAYWRIGHT")
        print("Адрес страницы:", page.url)

        blocks = page.locator("[data-editor-file-url]")

        print("Всего блоков:", blocks.count())

        for i in range(blocks.count()):
            block = blocks.nth(i)

            name = block.get_attribute(
                "data-editor-file-name"
            )

            print("\nБлок", i + 1)
            print("Имя:", repr(name))
            print("URL присутствует:",
                  bool(block.get_attribute("data-editor-file-url")))
            print("Совпадение:",
                  name == FILENAME)

            button = block.locator("button")

            print("Кнопок внутри:", button.count())

        print("\nПРОВЕРКА ЗАВЕРШЕНА")

        input("Нажми Enter для закрытия браузера...")

    finally:
        context.close()