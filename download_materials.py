
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
TOPICS_FILE = BASE_DIR / "topics.json"
DOWNLOAD_DIR = BASE_DIR / "downloads"
REPORT_FILE = BASE_DIR / "download_report.json"
PROFILE_DIR = BASE_DIR / "browser_data"

DOWNLOAD_DIR.mkdir(exist_ok=True)


def safe_filename(name):
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    return name.strip(" .") or "file"


def save_report(report):
    with open(REPORT_FILE, "w", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=4)


def main():
    if not TOPICS_FILE.exists():
        print("Ошибка: topics.json не найден!")
        return

    with open(TOPICS_FILE, "r", encoding="utf-8") as file:
        topics = json.load(file)

    print(f"Всего тем: {len(topics)}")
    report = []

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        for topic_number, topic in enumerate(topics, start=1):
            topic_name = topic.get("name", f"Тема {topic_number}")
            topic_url = topic.get("url")

            print("\n" + "=" * 60)
            print(f"ТЕМА {topic_number}/{len(topics)}: {topic_name}")

            result = {
                "number": topic_number,
                "name": topic_name,
                "url": topic_url,
                "downloaded": [],
                "errors": []
            }

            try:
                if not topic_url:
                    raise ValueError("Нет ссылки на тему")

                page.goto(
                    topic_url,
                    wait_until="domcontentloaded",
                    timeout=60000
                )
                page.wait_for_timeout(2000)

                buttons = page.get_by_role(
                    "button",
                    name="Скачать файл",
                    exact=True
                )

                count = buttons.count()
                print(f"Найдено файлов: {count}")

                for file_number in range(count):
                    try:
                        button = page.get_by_role(
                            "button",
                            name="Скачать файл",
                            exact=True
                        ).nth(file_number)

                        with page.expect_download(timeout=60000) as info:
                            button.click()

                        download = info.value
                        original_name = download.suggested_filename
                        filename = safe_filename(original_name)

                        save_path = DOWNLOAD_DIR / (
                            f"topic_{topic_number:02d}_"
                            f"{file_number + 1:02d}_{filename}"
                        )

                        counter = 2
                        while save_path.exists():
                            save_path = DOWNLOAD_DIR / (
                                f"topic_{topic_number:02d}_"
                                f"{file_number + 1:02d}_"
                                f"{counter}_{filename}"
                            )
                            counter += 1

                        download.save_as(str(save_path))

                        print(f"Скачан: {save_path.name}")

                        result["downloaded"].append({
                            "filename": save_path.name,
                            "original_filename": original_name,
                            "path": str(save_path)
                        })

                    except Exception as error:
                        message = (
                            f"Файл №{file_number + 1}: {error}"
                        )
                        print("Ошибка:", message)
                        result["errors"].append(message)

            except Exception as error:
                message = f"Ошибка темы: {error}"
                print(message)
                result["errors"].append(message)

            report.append(result)
            save_report(report)

        context.close()

    total_downloads = sum(
        len(item["downloaded"]) for item in report
    )
    total_errors = sum(
        len(item["errors"]) for item in report
    )
    empty_topics = sum(
        1 for item in report
        if not item["downloaded"]
    )

    print("\n" + "=" * 60)
    print("СКАЧИВАНИЕ ЗАВЕРШЕНО")
    print(f"Обработано тем: {len(report)}")
    print(f"Скачано файлов: {total_downloads}")
    print(f"Тем без скачанных файлов: {empty_topics}")
    print(f"Ошибок: {total_errors}")
    print(f"Отчёт: {REPORT_FILE}")
    print(f"Материалы: {DOWNLOAD_DIR}")


if __name__ == "__main__":
    main()
