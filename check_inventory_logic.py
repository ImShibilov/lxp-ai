
import json
from pathlib import Path
from collections import defaultdict
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
BROWSER_DIR = BASE_DIR / "browser_data"

TARGET_FILENAME = (
    "Презентация_учебная_практика_задание_3_курс_осень_.pdf"
)

FILES_WAIT_TIMEOUT = 12000


def load_inventory():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        records = None

        for key in ("files", "items", "inventory", "results"):
            if isinstance(data.get(key), list):
                records = data[key]
                break

        if records is None:
            raise ValueError("Не найден список файлов в inventory.")
    else:
        raise ValueError("Неизвестная структура inventory.")

    return [
        item for item in records
        if isinstance(item, dict)
        and item.get("topic_url")
        and item.get("filename")
    ]


def refuse_cookie_banner(page):
    try:
        banner = page.locator(".css-388pcc")

        if banner.count() == 0 or not banner.is_visible():
            print("Cookie-баннер не найден.")
            return

        button = banner.get_by_role(
            "button",
            name="Принять",
            exact=True
        )

        if button.count() > 0 and button.is_visible():
            button.click(timeout=10000)
            page.wait_for_timeout(1000)
            print("Cookie-баннер: нажата кнопка «Принять».")
        else:
            print("Кнопка «Принять» не найдена.")

    except Exception as error:
        print("Ошибка обработки баннера:", repr(error))


def wait_for_expected_files(page, items):
    expected_names = [
        str(item["filename"])
        for item in items
    ]

    print("\nОжидаемые имена из inventory:")
    for name in expected_names:
        print(" ", repr(name))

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

        print("\nОжидание завершено: все имена обнаружены.")

    except Exception as error:
        print("\nТайм-аут ожидания:", type(error).__name__)


def find_file_block(page, filename):
    blocks = page.locator("[data-editor-file-url]")

    print("\nБлоков на странице:", blocks.count())

    for index in range(blocks.count()):
        block = blocks.nth(index)

        try:
            block_name = block.get_attribute(
                "data-editor-file-name",
                timeout=3000
            )

            print(f"\nБлок {index + 1}")
            print("Имя на странице:", repr(block_name))
            print("Имя из inventory:", repr(filename))
            print("Совпадение:", block_name == filename)

            if block_name == filename:
                return block

        except Exception as error:
            print("Ошибка чтения блока:", repr(error))

    return None


def main():
    if not INVENTORY_FILE.exists():
        print("Не найден site_file_inventory.json")
        return

    records = load_inventory()

    matches = [
        item for item in records
        if item["filename"] == TARGET_FILENAME
    ]

    print("=" * 65)
    print("ПРОВЕРКА ДАННЫХ ИЗ INVENTORY")
    print("=" * 65)
    print("Всего записей в inventory:", len(records))
    print("Точных совпадений по имени:", len(matches))

    if not matches:
        print("Целевой файл в inventory не найден.")
        return

    for number, item in enumerate(matches, start=1):
        print(f"\nЗАПИСЬ {number}")
        print("Предмет:", repr(item.get("discipline_name")))
        print("Тема:", repr(item.get("topic_name")))
        print("URL темы:", repr(item.get("topic_url")))
        print("Имя файла:", repr(item.get("filename")))

    if len(matches) > 1:
        print(
            "\nНайдено несколько записей с одинаковым именем."
            "\nДля точной проверки нужно уточнить нужную запись."
        )
        return

    target = matches[0]
    topic_url = target["topic_url"]

    topic_items = [
        item for item in records
        if item["topic_url"] == topic_url
    ]

    print("\nФайлов в этой теме по inventory:", len(topic_items))

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        try:
            print("\nОткрываем страницу из inventory...")

            response = page.goto(
                topic_url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            print("Фактический URL:", page.url)

            if response:
                print("HTTP статус:", response.status)

            page.wait_for_timeout(1200)

            refuse_cookie_banner(page)

            wait_for_expected_files(page, topic_items)

            print("\nПРОВЕРКА ЦЕЛЕВОГО ФАЙЛА")

            block = find_file_block(
                page,
                target["filename"]
            )

            print("\n" + "=" * 65)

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

                print(
                    "Кнопка скачивания найдена:",
                    button.count() > 0
                )

            print("=" * 65)

            input("\nНажми Enter для закрытия браузера...")

        finally:
            context.close()


if __name__ == "__main__":
    main()
