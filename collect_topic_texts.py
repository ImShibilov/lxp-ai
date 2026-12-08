
import json
import re
from pathlib import Path
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "all_topics.json"
OUTPUT_DIR = BASE_DIR / "topic_texts"
OUTPUT_FILE = OUTPUT_DIR / "all_topic_texts.json"

BROWSER_DIR = BASE_DIR / "browser_data"

WAIT_AFTER_LOAD = 2000


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = path.with_suffix(path.suffix + ".tmp")

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)

    temp_path.replace(path)


def safe_filename(value):
    value = re.sub(r'[\\/:*?"<>|]', "_", value)
    value = re.sub(r"\s+", "_", value.strip())
    return value[:100] or "topic"


def extract_page_text(page):
    selectors = [
        "main",
        '[role="main"]',
        ".main-content",
        ".content",
        "body"
    ]

    for selector in selectors:
        locator = page.locator(selector).first

        try:
            if locator.count() > 0:
                text = locator.inner_text(timeout=5000).strip()

                if len(text) > 100:
                    return text
        except Exception:
            continue

    return ""


def main():
    if not INPUT_FILE.exists():
        print("Ошибка: all_topics.json не найден!")
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        topics = json.load(file)

    if OUTPUT_FILE.exists():
        with open(OUTPUT_FILE, "r", encoding="utf-8") as file:
            collected = json.load(file)
    else:
        collected = []

    # Не собираем повторно темы, которые уже успешно обработаны.
    completed = {
        item.get("topic_url")
        for item in collected
        if item.get("status") == "success"
    }

    remaining = [
        topic for topic in topics
        if topic.get("topic_url") not in completed
    ]

    print("=" * 60)
    print("СБОР ТЕКСТОВ УЧЕБНЫХ ТЕМ")
    print("=" * 60)
    print(f"Всего тем: {len(topics)}")
    print(f"Уже обработано: {len(completed)}")
    print(f"Осталось: {len(remaining)}")

    if not remaining:
        print("Все темы уже обработаны.")
        return

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        for number, topic in enumerate(remaining, start=1):
            discipline = topic.get(
                "discipline_name", "Без названия"
            )

            topic_name = topic.get(
                "topic_name", "Без названия"
            )

            topic_url = topic.get("topic_url", "")

            print("\n" + "=" * 60)
            print(f"ТЕМА {number}/{len(remaining)}")
            print("Дисциплина:", discipline)
            print("Тема:", topic_name)

            result = {
                "discipline_name": discipline,
                "discipline_url": topic.get("discipline_url", ""),
                "topic_name": topic_name,
                "topic_url": topic_url,
                "collected_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "status": "error",
                "text": "",
                "text_length": 0,
                "page_title": "",
                "error": ""
            }

            try:
                page.goto(
                    topic_url,
                    wait_until="domcontentloaded",
                    timeout=60000
                )

                page.wait_for_timeout(WAIT_AFTER_LOAD)

                result["page_title"] = page.title()

                # Проверяем, что не попали на страницу входа.
                current_url = page.url.lower()

                if "login" in current_url or "signin" in current_url:
                    raise RuntimeError(
                        "Сессия отсутствует или требуется авторизация"
                    )

                text = extract_page_text(page)

                if not text:
                    raise RuntimeError(
                        "Не удалось извлечь текст страницы"
                    )

                result["text"] = text
                result["text_length"] = len(text)
                result["status"] = "success"

                filename = (
                    f"{number:04d}_"
                    f"{safe_filename(discipline)}_"
                    f"{safe_filename(topic_name)}.txt"
                )

                text_path = OUTPUT_DIR / filename

                with open(
                    text_path,
                    "w",
                    encoding="utf-8"
                ) as file:
                    file.write(text)

                result["text_file"] = str(text_path)

                print("Успешно!")
                print("Символов:", len(text))

            except Exception as error:
                result["error"] = str(error)

                print("Ошибка:", error)

            collected.append(result)

            # Сохраняем результат после каждой темы.
            save_json(OUTPUT_FILE, collected)

        context.close()

    successful = sum(
        1 for item in collected
        if item.get("status") == "success"
    )

    failed = sum(
        1 for item in collected
        if item.get("status") == "error"
    )

    print("\n" + "=" * 60)
    print("СБОР ТЕКСТОВ ЗАВЕРШЁН")
    print("=" * 60)
    print("Всего записей:", len(collected))
    print("Успешно:", successful)
    print("Ошибок:", failed)
    print("Результат:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
