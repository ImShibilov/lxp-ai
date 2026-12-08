from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/b0a6d7a0-aaae-4a55-8a24-3e29713229f3/topics/adba8ae3-2e7d-407d-8fce-a9f47b30413e"

print("=" * 65)
print("ПРОВЕРКА ФАЙЛА Tema_2.1.pdf НА СТРАНИЦЕ HDFS")
print("=" * 65)

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(Path("browser_data").resolve()),
        headless=False,
    )

    page = context.pages[0] if context.pages else context.new_page()

    print("\nОткрываем страницу темы...")
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)

    print("\n1. БЛОКИ С ФАЙЛАМИ")
    blocks = page.locator("[data-editor-file-name]")
    count = blocks.count()
    print("Найдено блоков:", count)

    for i in range(count):
        block = blocks.nth(i)
        print(
            f"{i + 1}. "
            f"Имя: {block.get_attribute('data-editor-file-name')} | "
            f"URL: {block.get_attribute('data-editor-file-url')}"
        )

    print("\n2. КНОПКИ СКАЧИВАНИЯ")
    buttons = page.locator("button")
    found = 0

    for i in range(buttons.count()):
        button = buttons.nth(i)
        text = (button.inner_text() or "").strip()

        if "скачать файл" in text.casefold():
            found += 1
            print(f"{found}. Текст кнопки: {text}")
            print("   Видима:", button.is_visible())
            print("   HTML:", button.evaluate("(el) => el.outerHTML"))

    print("\nВсего кнопок «Скачать файл»:", found)

    print("\nПроверка завершена. Ничего не скачивали.")
    context.close()