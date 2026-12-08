import json
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

URL = (
    "https://newlxp.ru/education/"
    "04329772-ff8b-4123-a65b-298e1fa799fb/"
    "disciplines/b0a6d7a0-aaae-4a55-8a24-3e29713229f3"
)

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir="browser_data",
        headless=False,
        viewport={"width": 1440, "height": 900}
    )

    page = context.pages[0] if context.pages else context.new_page()

    print("Открываем дисциплину Big Data...")

    page.goto(URL, wait_until="domcontentloaded")
    page.wait_for_timeout(4000)

    links = page.locator("a[href*='/topics/']")

    topics = []
    seen = set()

    for i in range(links.count()):
        link = links.nth(i)

        name = link.inner_text().strip()
        href = link.get_attribute("href")

        if not href:
            continue

        full_url = urljoin(URL, href)

        if full_url in seen:
            continue

        seen.add(full_url)

        topics.append({
            "name": name,
            "url": full_url
        })

    output_path = Path("topics.json")

    output_path.write_text(
        json.dumps(
            topics,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )

    print("\nСписок тем успешно сохранён!")
    print("Количество тем:", len(topics))
    print("Файл:", output_path.resolve())

    input("\nНажми Enter для закрытия браузера...")
    context.close()