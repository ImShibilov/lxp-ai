from playwright.sync_api import sync_playwright

URL = "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/b0a6d7a0-aaae-4a55-8a24-3e29713229f3/topics/5ac2b0f5-0daf-45b8-80ab-57b79135b6e8"

with sync_playwright() as p:
    browser = p.chromium.launch_persistent_context(
        user_data_dir="browser_data",
        headless=False,
        accept_downloads=True
    )

    page = browser.pages[0]
    page.goto(URL)
    page.wait_for_load_state("networkidle")

    buttons = page.get_by_role("button", name="Скачать файл")

    print("Найдено кнопок:", buttons.count())

    for i in range(buttons.count()):
        print(f"\nНажми Enter, чтобы проверить кнопку №{i + 1}")
        input()

        try:
            with page.expect_download(timeout=15000) as download_info:
                buttons.nth(i).click()

            download = download_info.value

            print("Имя файла:", download.suggested_filename)

            path = f"downloads/test_{i + 1}_{download.suggested_filename}"
            download.save_as(path)

            print("Сохранён:", path)

        except Exception as e:
            print("Скачивание не обнаружено:", str(e)[:300])

    input("\nПроверка завершена. Нажми Enter...")
    browser.close()