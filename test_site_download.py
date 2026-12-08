
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
OUTPUT_DIR = BASE_DIR / "downloads_test"
DISCIPLINE_NAME = "Big Data"

OUTPUT_DIR.mkdir(exist_ok=True)


def safe_filename(name):
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    return name.strip(" .") or "downloaded_file"


def main():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        inventory = json.load(file)

    if isinstance(inventory, dict):
        files = inventory.get("files", [])
    else:
        files = inventory

    target = next(
        (
            item for item in files
            if item.get("discipline_name") == DISCIPLINE_NAME
            and item.get("extension", "").lower() == ".pdf"
        ),
        None
    )

    if not target:
        print("PDF-файл Big Data не найден в инвентаризации.")
        return

    print("=" * 60)
    print("ТЕСТОВОЕ СКАЧИВАНИЕ PDF")
    print("=" * 60)
    print("Дисциплина:", target["discipline_name"])
    print("Тема:", target["topic_name"])
    print("Файл:", target["filename"])

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(BASE_DIR / "browser_data"),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        try:
            print("\nОткрываем нужную тему...")

            response = page.goto(
                target["topic_url"],
                wait_until="domcontentloaded",
                timeout=60000
            )

            page.wait_for_timeout(4000)

            if response:
                print("HTTP статус:", response.status)

            blocks = page.locator("[data-editor-file-url]")
            print("Файловых блоков на странице:", blocks.count())

            selected_block = None

            for index in range(blocks.count()):
                block = blocks.nth(index)

                name = block.get_attribute(
                    "data-editor-file-name"
                )

                if name == target["filename"]:
                    selected_block = block
                    break

            if selected_block is None:
                print("\nНужный файл не появился в DOM.")
                print("Проверим, есть ли кнопки скачивания:")

                buttons = page.get_by_role("button").filter(
                    has_text="Скачать файл"
                )

                print("Кнопок «Скачать файл»:", buttons.count())
                return

            print("\nФайловый блок найден.")

            button = selected_block.locator("button").filter(
                has_text="Скачать файл"
            ).first

            if button.count() == 0:
                print("Кнопка скачивания внутри блока не найдена.")
                return

            print("Нажимаем кнопку скачивания...")

            with page.expect_download(timeout=60000) as download_info:
                button.click()

            download = download_info.value

            output_path = OUTPUT_DIR / safe_filename(
                download.suggested_filename or target["filename"]
            )

            download.save_as(str(output_path))

            size = output_path.stat().st_size

            print("\nФайл сохранён:", output_path)
            print("Размер:", size, "байт")

            with open(output_path, "rb") as file:
                signature = file.read(8)

            if signature.startswith(b"%PDF-"):
                print("Проверка формата: PDF подтверждён.")
            else:
                print("ПРЕДУПРЕЖДЕНИЕ: сигнатура PDF не подтверждена.")
                print("Первые байты:", signature)

            print("\nТЕСТ ЗАВЕРШЁН.")

        except Exception as error:
            print("\nОШИБКА:", error)

        finally:
            input("\nНажми Enter для закрытия браузера...")
            context.close()


if __name__ == "__main__":
    main()
