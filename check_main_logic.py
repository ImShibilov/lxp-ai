
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/dc0d622e-24d8-4cd8-a7fd-021fa8a99903/topics/43c7caac-78cd-4f49-b220-c9f5a68c9591"

FILENAME = "Презентация_учебная_практика_задание_3_курс_осень_.pdf"

BASE_DIR = Path(__file__).resolve().parent
BROWSER_DIR = BASE_DIR / "browser_data"

FILES_WAIT_TIMEOUT = 12000


def refuse_cookie_banner(page):
    try:
        banner = page.locator(".css-388pcc")

        if banner.count() == 0 or not banner.is_visible():
            print("Cookie-баннер не найден.")
            return

        accept_button = banner.get_by_role(
            "button",
            name="Принять",
            exact=True
        )

        if accept_button.count() > 0 and accept_button.is_visible():
            accept_button.click(timeout=10000)
            page.wait_for_timeout(1000)
            print("Cookie-баннер: нажата кнопка «Принять».")
        else:
            print("Cookie-баннер найден, кнопка «Принять» не найдена.")

    except Exception as error:
        print("Ошибка обработки баннера:", repr(error))


def wait_for_expected_files(page):
    expected_names = [FILENAME]

    print("\nОжидание появления файла (до 12 секунд)...")

    try:
        page.wait_for_function(
            """
            (names) => {
                const blocks = Array.from(
                    document.querySelectorAll(
                        "[data-editor-file-name]"
                    )
                );

                const found = new Set(
                    blocks.map(block =>
                        block.getAttribute("data-editor-file-name")
                    )
                );

                return names.every(name => found.has(name));
            }
            """,
            arg=expected_names,
            timeout=FILES_WAIT_TIMEOUT
        )

        print("Ожидаемый файл появился.")

    except Exception as error:
        print("Ожидание завершилось тайм-аутом:", type(error).__name__)


def find_file_block(page, filename):
    blocks = page.locator("[data-editor-file-url]")

    print("Блоков с data-editor-file-url:", blocks.count())

    for index in range(blocks.count()):
        block = blocks.nth(index)

        try:
            block_name = block.get_attribute(
                "data-editor-file-name",
                timeout=3000
            )

            print(f"Блок {index + 1}: {repr(block_name)}")
            print("Совпадение:", block_name == filename)

            if block_name == filename:
                return block

        except Exception as error:
            print("Ошибка чтения блока:", repr(error))

    return None


with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(BROWSER_DIR),
        headless=False,
        accept_downloads=True
    )

    page = context.new_page()

    try:
        print("=" * 60)
        print("ДИАГНОСТИКА ЛОГИКИ ОСНОВНОГО ЗАГРУЗЧИКА")
        print("=" * 60)

        response = page.goto(
            URL,
            wait_until="domcontentloaded",
            timeout=60000
        )

        print("Адрес страницы:", page.url)

        if response:
            print("HTTP статус:", response.status)

        print("\nОжидание 1,2 секунды...")
        page.wait_for_timeout(1200)

        print("\nОбработка cookie-баннера...")
        refuse_cookie_banner(page)

        wait_for_expected_files(page)

        print("\nПЕРВЫЙ ПОИСК")
        block = find_file_block(page, FILENAME)

        if block is None:
            print("\nБлок не найден. Ожидание ещё 2 секунды...")
            page.wait_for_timeout(2000)

            print("\nПОВТОРНЫЙ ПОИСК")
            block = find_file_block(page, FILENAME)

        print("\n" + "=" * 60)

        if block is None:
            print("ИТОГ: БЛОК НЕ НАЙДЕН")
        else:
            print("ИТОГ: БЛОК НАЙДЕН")

            print(
                "URL присутствует:",
                bool(block.get_attribute("data-editor-file-url"))
            )

            button = block.locator("button").filter(
                has_text="Скачать файл"
            ).first

            print("Кнопка скачивания найдена:", button.count() > 0)

        print("=" * 60)
        input("\nНажми Enter для закрытия браузера...")

    finally:
        context.close()
