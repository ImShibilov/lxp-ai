from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/b0a6d7a0-aaae-4a55-8a24-3e29713229f3/topics/adba8ae3-2e7d-407d-8fce-a9f47b30413e"

FILENAME = "Tema_2.1.pdf"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(Path("browser_data").resolve()),
        headless=False,
        accept_downloads=True
    )

    page = context.new_page()

    print("Открываем страницу...")
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)

    page.wait_for_timeout(1200)

    blocks = page.locator("[data-editor-file-url]")

    print("\nПоиск сразу после паузы 1.2 секунды")
    print("Количество блоков:", blocks.count())

    found = None

    for index in range(blocks.count()):
        block = blocks.nth(index)

        name = block.get_attribute(
            "data-editor-file-name",
            timeout=3000
        )

        print(f"Блок {index + 1}: {name}")

        if name == FILENAME:
            found = block

    print("\nРезультат первого поиска:", found is not None)

    if found is None:
        print("Ждём ещё 2 секунды...")
        page.wait_for_timeout(2000)

        blocks = page.locator("[data-editor-file-url]")

        for index in range(blocks.count()):
            block = blocks.nth(index)
            name = block.get_attribute("data-editor-file-name")

            print(f"Повторный блок {index + 1}: {name}")

            if name == FILENAME:
                found = block

    print("\nРезультат повторного поиска:", found is not None)

    if found is not None:
        print(
            "URL файла:",
            found.get_attribute("data-editor-file-url")
        )
        print(
            "Кнопок внутри блока:",
            found.locator("button").count()
        )

    print("\nДиагностика завершена. Скачивания не было.")
    context.close()