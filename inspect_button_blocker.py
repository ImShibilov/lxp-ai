
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

BASE_DIR = Path(__file__).resolve().parent
INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
PROFILE_DIR = BASE_DIR / "browser_data"

TARGET_DISCIPLINE = "Тестирование. Проектирование тестов"
TARGET_TOPIC = "Проектирование тестов на основе моделей"
TARGET_FILENAME = "S01_T03.pptx"


def describe_element(element):
    if not element:
        return None

    return {
        "tag": element.get("tag"),
        "class": element.get("class"),
        "id": element.get("id"),
        "text": element.get("text"),
        "role": element.get("role"),
        "pointer_events": element.get("pointer_events"),
        "position": element.get("position"),
        "z_index": element.get("z_index"),
        "visibility": element.get("visibility"),
        "display": element.get("display"),
    }


def main():
    print("=" * 65)
    print("ДИАГНОСТИКА ЭЛЕМЕНТА, ПЕРЕКРЫВАЮЩЕГО КНОПКУ")
    print("=" * 65)

    if not INVENTORY_FILE.exists():
        print("ОШИБКА: site_file_inventory.json не найден.")
        return

    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        inventory = json.load(file)

    records = inventory.get("files", [])

    target = next(
        (
            item for item in records
            if item.get("discipline_name") == TARGET_DISCIPLINE
            and item.get("topic_name") == TARGET_TOPIC
            and item.get("filename") == TARGET_FILENAME
        ),
        None
    )

    if not target:
        print("ОШИБКА: запись файла не найдена в инвентаризации.")
        return

    topic_url = target["topic_url"]

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True,
            viewport={"width": 1440, "height": 1000},
        )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            print("\nОткрываем страницу темы...")
            response = page.goto(
                topic_url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            if response:
                print(f"HTTP страницы: {response.status}")

            page.wait_for_timeout(3000)

            file_block = page.locator(
                '[data-editor-file-name="S01_T03.pptx"]'
            ).first

            file_block.wait_for(state="attached", timeout=20000)

            button = file_block.locator("button").filter(
                has_text="Скачать файл"
            ).first

            button.wait_for(state="visible", timeout=15000)

            print("Блок и кнопка найдены.")

            button.scroll_into_view_if_needed()
            page.wait_for_timeout(1500)

            result = button.evaluate("""
                button => {
                    const rect = button.getBoundingClientRect();
                    const x = rect.left + rect.width / 2;
                    const y = rect.top + rect.height / 2;

                    const topElement = document.elementFromPoint(x, y);

                    function info(el) {
                        if (!el) return null;

                        const style = window.getComputedStyle(el);
                        const r = el.getBoundingClientRect();

                        return {
                            tag: el.tagName,
                            class: String(el.className || "").slice(0, 250),
                            id: el.id || "",
                            text: (el.innerText || el.textContent || "")
                                .trim().replace(/\\s+/g, " ").slice(0, 160),
                            role: el.getAttribute("role"),
                            pointer_events: style.pointerEvents,
                            position: style.position,
                            z_index: style.zIndex,
                            visibility: style.visibility,
                            display: style.display,
                            rect: {
                                x: Math.round(r.x),
                                y: Math.round(r.y),
                                width: Math.round(r.width),
                                height: Math.round(r.height)
                            }
                        };
                    }

                    const ancestors = [];
                    let current = topElement;

                    for (let i = 0; current && i < 8; i++) {
                        ancestors.push(info(current));
                        current = current.parentElement;
                    }

                    return {
                        button: info(button),
                        element_at_button_center: info(topElement),
                        is_button_or_child:
                            topElement === button || button.contains(topElement),
                        ancestors: ancestors
                    };
                }
            """)

            print("\n" + "=" * 65)
            print("КНОПКА И ЭЛЕМЕНТ ПОД УКАЗАТЕЛЕМ")
            print("=" * 65)
            print(json.dumps(result, ensure_ascii=False, indent=2))

            print("\n" + "=" * 65)
            print("ПРОВЕРКА ПЕРЕКРЫВАЮЩИХ ЭЛЕМЕНТОВ")
            print("=" * 65)

            overlays = page.evaluate("""
                () => {
                    return Array.from(document.querySelectorAll("body *"))
                        .map(el => {
                            const s = getComputedStyle(el);
                            const r = el.getBoundingClientRect();

                            return {
                                tag: el.tagName,
                                class: String(el.className || "").slice(0, 180),
                                id: el.id || "",
                                text: (el.innerText || el.textContent || "")
                                    .trim().replace(/\\s+/g, " ").slice(0, 100),
                                position: s.position,
                                z_index: s.zIndex,
                                pointer_events: s.pointerEvents,
                                rect: {
                                    x: Math.round(r.x),
                                    y: Math.round(r.y),
                                    width: Math.round(r.width),
                                    height: Math.round(r.height)
                                }
                            };
                        })
                        .filter(el =>
                            el.position === "fixed" ||
                            el.position === "sticky"
                        )
                        .slice(0, 40);
                }
            """)

            if overlays:
                for index, item in enumerate(overlays, 1):
                    print(f"\nЭлемент {index}:")
                    print(json.dumps(item, ensure_ascii=False, indent=2))
            else:
                print("Элементы fixed/sticky не обнаружены.")

            screenshot_path = BASE_DIR / "download_button_diagnostic.png"
            page.screenshot(path=str(screenshot_path), full_page=False)

            print("\nСкриншот сохранён:")
            print(screenshot_path)

            print("\nДиагностика завершена. Ничего не скачивали.")

            input("\nНажми Enter, чтобы закрыть браузер...")

        except PlaywrightTimeoutError as error:
            print("\nТАЙМАУТ:")
            print(str(error)[:1500])

        except Exception as error:
            print("\nОШИБКА:")
            print(type(error).__name__, str(error)[:1500])

        finally:
            context.close()


if __name__ == "__main__":
    main()
