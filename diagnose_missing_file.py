
import json
import hashlib
from pathlib import Path
from collections import Counter
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent

PROGRESS_FILE = BASE_DIR / "site_download_progress.json"
INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"


def make_item_key(item):
    raw = "|".join([
        str(item.get("discipline_url", "")),
        str(item.get("topic_url", "")),
        str(item.get("filename", ""))
    ])

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def load_inventory():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        return data

    for key in ("files", "items", "inventory", "results"):
        if isinstance(data.get(key), list):
            return data[key]

    raise ValueError("Не удалось определить список файлов в инвентаризации.")


def main():
    with open(PROGRESS_FILE, "r", encoding="utf-8") as file:
        progress = json.load(file)

    inventory = load_inventory()
    progress_items = progress.get("items", {})

    inventory_by_key = {
        make_item_key(item): item
        for item in inventory
    }

    errors = []

    for key, status in progress_items.items():
        if status.get("status") != "error":
            continue

        item = inventory_by_key.get(key)

        if item:
            errors.append((key, status, item))
        else:
            print("Предупреждение: запись не найдена в инвентаризации.")

    print("=" * 60)
    print("СОПОСТАВЛЕНИЕ ОШИБОК")
    print("=" * 60)
    print("Всего записей инвентаризации:", len(inventory))
    print("Всего записей прогресса:", len(progress_items))
    print("Ошибок сопоставлено:", len(errors))

    reasons = Counter(
        status.get("reason", "Причина не указана")
        for _, status, _ in errors
    )

    print("\nПричины ошибок:")

    for reason, count in reasons.most_common():
        print(f"{count}: {reason[:120]}")

    missing = [
        entry for entry in errors
        if entry[1].get("reason") == "Файловый блок не найден"
    ]

    if not missing:
        print("\nНет ошибок «Файловый блок не найден».")
        return

    key, status, target = missing[0]

    print("\n" + "=" * 60)
    print("ДИАГНОСТИКА ПЕРВОЙ ПРОБЛЕМНОЙ СТРАНИЦЫ")
    print("=" * 60)

    print("Дисциплина:", target.get("discipline_name"))
    print("Тема:", target.get("topic_name"))
    print("Ожидаемый файл:", target.get("filename"))

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(BASE_DIR / "browser_data"),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        try:
            print("\nОткрываем страницу...")

            response = page.goto(
                target["topic_url"],
                wait_until="domcontentloaded",
                timeout=60000
            )

            if response:
                print("HTTP статус:", response.status)

            page.wait_for_timeout(7000)

            blocks = page.locator("[data-editor-file-url]")

            print("\nФайловых блоков:", blocks.count())
            print("\nНАЙДЕННЫЕ ИМЕНА ФАЙЛОВ:")

            for i in range(blocks.count()):
                name = blocks.nth(i).get_attribute(
                    "data-editor-file-name"
                )
                print(f"{i + 1}. {name}")

            print("\nКНОПКИ, СВЯЗАННЫЕ С МАТЕРИАЛАМИ:")

            buttons = page.get_by_role("button")
            found = 0

            for i in range(buttons.count()):
                button = buttons.nth(i)

                try:
                    text = button.inner_text(timeout=1000).strip()
                    text = " ".join(text.split())

                    if any(word in text.lower() for word in (
                        "материал", "лекци", "скачать",
                        "файл", "показать", "открыть",
                        "развернуть"
                    )):
                        print(
                            f"{i + 1}. {text[:150]} "
                            f"| visible={button.is_visible()}"
                        )
                        found += 1

                except Exception:
                    continue

            if found == 0:
                print("Подходящих кнопок не найдено.")

            print("\nТЕКСТ СТРАНИЦЫ:")

            body_text = page.locator("body").inner_text()

            lines = [
                line.strip()
                for line in body_text.splitlines()
                if line.strip()
            ]

            for line in lines[:35]:
                print(line[:180])

            print("\nДиагностика завершена.")

        except Exception as error:
            print("\nОШИБКА:", str(error)[:500])

        finally:
            input("\nНажми Enter для закрытия браузера...")
            context.close()


if __name__ == "__main__":
    main()
