
import json
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
PROFILE_DIR = BASE_DIR / "browser_data"

TARGET_DISCIPLINE = "Тестирование. Проектирование тестов"
TARGET_TOPIC = "Проектирование тестов на основе моделей"
TARGET_FILENAME = "S01_T03.pptx"


def safe_host(url):
    try:
        return urlparse(url).hostname or "unknown"
    except Exception:
        return "unknown"


def main():
    if not INVENTORY_FILE.exists():
        print("Не найден site_file_inventory.json")
        return

    with open(INVENTORY_FILE, "r", encoding="utf-8") as f:
        inventory = json.load(f)

    # ВАЖНО: записи находятся внутри inventory["files"]
    items = inventory.get("files", [])

    target = next(
        (
            item for item in items
            if item.get("discipline_name") == TARGET_DISCIPLINE
            and item.get("topic_name") == TARGET_TOPIC
            and item.get("filename") == TARGET_FILENAME
        ),
        None
    )

    if not target:
        print("Нужная запись не найдена.")
        return

    topic_url = target.get("topic_url")

    if not topic_url:
        print("У записи отсутствует адрес страницы темы.")
        return

    print("=" * 65)
    print("ДИАГНОСТИКА ОДНОГО СКАЧИВАНИЯ")
    print("=" * 65)
    print("Дисциплина:", TARGET_DISCIPLINE)
    print("Тема:", TARGET_TOPIC)
    print("Файл:", TARGET_FILENAME)
    print("Запись найдена в инвентаризации.")
    print("Открываем страницу...")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.pages[0] if context.pages else context.new_page()

        def on_download(download):
            print(
                "[DOWNLOAD] Скачивание:",
                download.suggested_filename
            )

        def on_popup(popup):
            print("[POPUP] Открыта новая вкладка.")
            popup.on(
                "domcontentloaded",
                lambda: print(
                    "[POPUP] Домен:",
                    safe_host(popup.url)
                )
            )

        def on_response(response):
            resource_type = response.request.resource_type

            if resource_type in ("document", "xhr", "fetch"):
                print(
                    f"[RESPONSE] HTTP {response.status} | "
                    f"{resource_type} | "
                    f"{safe_host(response.url)}"
                )

        def on_request_failed(request):
            print(
                "[REQUEST FAILED]",
                request.failure,
                "|",
                request.resource_type,
                "|",
                safe_host(request.url)
            )

        page.on("download", on_download)
        page.on("popup", on_popup)
        page.on("response", on_response)
        page.on("requestfailed", on_request_failed)

        try:
            response = page.goto(
                topic_url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            print(
                "HTTP страницы:",
                response.status if response else "не определён"
            )

            page.wait_for_timeout(3000)

            file_block = page.locator(
                '[data-editor-file-name="S01_T03.pptx"]'
            ).first

            try:
                file_block.wait_for(
                    state="visible",
                    timeout=15000
                )
            except Exception:
                print("Блок файла не появился.")
                print("Текущий домен страницы:", safe_host(page.url))
                return

            print("Блок файла найден.")

            button = file_block.locator("button").filter(
                has_text="Скачать файл"
            ).first

            if button.count() == 0:
                print("Кнопка «Скачать файл» не найдена.")
                return

            print("Кнопка видима:", button.is_visible())
            print("Кнопка активна:", button.is_enabled())

            print("\nВыполняем одно обычное нажатие...")
            button.scroll_into_view_if_needed()
            page.wait_for_timeout(1000)
            button.click(timeout=10000)

            print("[CLICK] Нажатие выполнено.")
            print("Наблюдаем за событиями 15 секунд...")

            page.wait_for_timeout(15000)

            print("\nКоличество открытых вкладок:", len(context.pages))
            print("Текущий домен страницы:", safe_host(page.url))
            print("Диагностика завершена.")

        except Exception as e:
            print(
                "\nОШИБКА:",
                type(e).__name__,
                str(e)[:500]
            )

        finally:
            context.close()


if __name__ == "__main__":
    main()
