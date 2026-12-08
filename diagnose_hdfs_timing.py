from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://newlxp.ru/education/04329772-ff8b-4123-a65b-298e1fa799fb/disciplines/b0a6d7a0-aaae-4a55-8a24-3e29713229f3/topics/adba8ae3-2e7d-407d-8fce-a9f47b30413e"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=str(Path("browser_data").resolve()),
        headless=False
    )

    page = context.new_page()

    for attempt in range(1, 6):
        print(f"\nПРОВЕРКА {attempt}/5")

        page.goto(URL, wait_until="domcontentloaded", timeout=60000)

        for second in range(0, 11):
            count = page.locator("[data-editor-file-name]").count()
            print(f"Через {second} сек.: блоков {count}")

            if count >= 2:
                break

            page.wait_for_timeout(1000)

    context.close()

print("\nПроверки завершены. Скачивания не было.")