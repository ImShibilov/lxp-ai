
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / "browser_data"
INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"

DISCIPLINE = "Тестирование. Проектирование тестов"
TOPIC = "Проектирование тестов на основе моделей"
FILENAME = "S01_T03.pptx"


def main():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        inventory = json.load(file)

    record = next(
        (
            item for item in inventory.get("files", [])
            if item.get("discipline_name") == DISCIPLINE
            and item.get("topic_name") == TOPIC
            and item.get("filename") == FILENAME
        ),
        None
    )

    if not record:
        print("ОШИБКА: файл не найден в инвентаризации.")
        return

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            print("Открываем страницу...")
            page.goto(
                record["topic_url"],
                wait_until="domcontentloaded",
                timeout=60000
            )
            page.wait_for_timeout(3000)

            banner = page.locator(".css-388pcc").first

            if not banner.count() or not banner.is_visible():
                print("Cookie-баннер не обнаружен.")
            else:
                print("\nCOOKIE-БАННЕР НАЙДЕН")
                print("Текст:")
                print((banner.inner_text() or "")[:1000])

                buttons = banner.locator("button")

                print("\nНайденные кнопки:")
                for i in range(buttons.count()):
                    button = buttons.nth(i)
                    print(
                        f"{i + 1}. "
                        f"Текст: {button.inner_text()!r}; "
                        f"видима: {button.is_visible()}; "
                        f"активна: {not button.is_disabled()}"
                    )

                reject_button = banner.get_by_role(
                    "button",
                    name="Отказаться",
                    exact=True
                )

                print("\nКнопка «Отказаться» найдена:",
                      reject_button.count() > 0)

            print("\nПроверка завершена. Никаких кнопок не нажимали.")
            input("Нажми Enter для закрытия браузера...")

        finally:
            context.close()


if __name__ == "__main__":
    main()
