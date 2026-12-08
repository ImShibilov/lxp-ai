
import json
import re
import time
import hashlib
from pathlib import Path
from collections import defaultdict

from playwright.sync_api import sync_playwright


BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
PROGRESS_FILE = BASE_DIR / "site_download_progress.json"
OUTPUT_DIR = BASE_DIR / "downloads_site"
BROWSER_DIR = BASE_DIR / "browser_data"

PAGE_TIMEOUT = 60000
DOWNLOAD_PAUSE = 1.0


def save_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")

    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)

    temporary.replace(path)


def safe_name(value):
    value = str(value or "unknown")
    value = re.sub(r'[<>:"/\\|?*]', "_", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .")[:100] or "unknown"


def short_hash(value):
    return hashlib.sha256(
        str(value).encode("utf-8")
    ).hexdigest()[:10]


def make_item_key(item):
    raw = "|".join([
        str(item.get("discipline_url", "")),
        str(item.get("topic_url", "")),
        str(item.get("filename", ""))
    ])

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def make_output_path(item):
    discipline = safe_name(item.get("discipline_name"))
    topic = safe_name(item.get("topic_name"))

    discipline_id = short_hash(
        item.get("discipline_url", discipline)
    )

    topic_id = short_hash(
        item.get("topic_url", topic)
    )

    folder = (
        OUTPUT_DIR
        / f"{discipline}_{discipline_id}"
        / f"{topic}_{topic_id}"
    )

    folder.mkdir(parents=True, exist_ok=True)

    return folder / safe_name(item["filename"])


def check_file(path):
    if not path.exists() or path.stat().st_size == 0:
        return False, "Файл отсутствует или пустой"

    if path.suffix.lower() == ".pdf":
        with open(path, "rb") as file:
            if not file.read(8).startswith(b"%PDF-"):
                return False, "Не подтверждена сигнатура PDF"

    return True, "OK"


def clean_error(error):
    message = re.sub(
        r"https?://\S+",
        "[URL скрыт]",
        str(error)
    )

    return f"{type(error).__name__}: {message[:400]}"


def find_block(page, filename):
    blocks = page.locator("[data-editor-file-url]")

    for index in range(blocks.count()):
        block = blocks.nth(index)

        try:
            name = block.get_attribute(
                "data-editor-file-name",
                timeout=3000
            )

            if name == filename:
                return block

        except Exception:
            continue

    return None


def download_with_fallback(page, button, output_path):
    """
    Сначала обычный клик.
    Если Playwright не может дождаться стабильности кнопки,
    повторяет действие с force=True после проверки кнопки.
    """

    temporary_path = output_path.with_name(
        output_path.stem + ".retry" + output_path.suffix
    )

    if temporary_path.exists():
        temporary_path.unlink()

    # Первая попытка: обычный клик.
    try:
        button.wait_for(state="visible", timeout=10000)

        if not button.is_enabled():
            raise RuntimeError("Кнопка отключена")

        button.evaluate(
            "(element) => element.scrollIntoView({block: 'center'})"
        )

        with page.expect_download(timeout=PAGE_TIMEOUT) as info:
            button.click(timeout=4000)

        download = info.value
        download.save_as(str(temporary_path))

    except Exception as normal_error:
        print(
            "Обычный клик не сработал. "
            "Пробуем принудительный клик."
        )

        if temporary_path.exists():
            temporary_path.unlink()

        # Повторно проверяем кнопку перед force click.
        button.wait_for(state="visible", timeout=10000)

        if not button.is_enabled():
            raise RuntimeError(
                "Кнопка скачивания отключена"
            )

        button.evaluate(
            "(element) => element.scrollIntoView({block: 'center'})"
        )

        with page.expect_download(timeout=PAGE_TIMEOUT) as info:
            button.click(
                force=True,
                timeout=10000
            )

        download = info.value
        download.save_as(str(temporary_path))

    valid, message = check_file(temporary_path)

    if not valid:
        if temporary_path.exists():
            temporary_path.unlink()

        raise RuntimeError(message)

    size = temporary_path.stat().st_size
    temporary_path.replace(output_path)

    return size


def main():
    if not INVENTORY_FILE.exists():
        print("Не найден site_file_inventory.json")
        return

    if not PROGRESS_FILE.exists():
        print("Не найден site_download_progress.json")
        return

    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        inventory_data = json.load(file)

    if isinstance(inventory_data, list):
        records = inventory_data
    else:
        records = None

        for name in ("files", "items", "inventory", "results"):
            if isinstance(inventory_data.get(name), list):
                records = inventory_data[name]
                break

        if records is None:
            print("Неизвестная структура inventory")
            return

    with open(PROGRESS_FILE, "r", encoding="utf-8") as file:
        progress = json.load(file)

    if not isinstance(progress.get("items"), dict):
        print("Некорректная структура файла прогресса")
        return

    progress_items = progress["items"]

    # Выбираем только записи со статусом error.
    failed_records = []

    for item in records:
        key = make_item_key(item)
        status = progress_items.get(key, {}).get("status")

        if status == "error":
            failed_records.append(item)

    if not failed_records:
        print("Ошибок для повторной загрузки нет.")
        return

    topics = defaultdict(list)

    for item in failed_records:
        topics[item["topic_url"]].append(item)

    print("=" * 65)
    print("ПОВТОРНАЯ ЗАГРУЗКА ПРОБЛЕМНЫХ ФАЙЛОВ")
    print("=" * 65)
    print("Файлов для повторной загрузки:", len(failed_records))
    print("Страниц:", len(topics))
    print("Успешные файлы не затрагиваются.")
    print()

    completed = 0
    failed = 0

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        try:
            for page_number, (topic_url, items) in enumerate(
                topics.items(), start=1
            ):
                first = items[0]

                print()
                print("-" * 65)
                print(f"СТРАНИЦА {page_number}/{len(topics)}")
                print("Дисциплина:", first.get("discipline_name"))
                print("Тема:", first.get("topic_name"))

                try:
                    response = page.goto(
                        topic_url,
                        wait_until="domcontentloaded",
                        timeout=PAGE_TIMEOUT
                    )

                    if response and response.status >= 400:
                        raise RuntimeError(
                            f"HTTP статус {response.status}"
                        )

                    page.wait_for_timeout(2000)

                except Exception as error:
                    print("Ошибка открытия страницы:", clean_error(error))
                    failed += len(items)
                    continue

                for item in items:
                    key = make_item_key(item)
                    filename = item["filename"]
                    output_path = make_output_path(item)

                    # Если файл уже появился и прошёл проверку,
                    # просто исправляем запись в прогрессе.
                    if output_path.exists():
                        valid, _ = check_file(output_path)

                        if valid:
                            progress_items[key] = {
                                "status": "success",
                                "filename": filename,
                                "size": output_path.stat().st_size
                            }

                            completed += 1
                            save_json(PROGRESS_FILE, progress)

                            print("Уже существует и проверен:", filename)
                            continue

                    print()
                    print("Файл:", filename)

                    try:
                        block = find_block(page, filename)

                        if block is None:
                            page.wait_for_timeout(2000)
                            block = find_block(page, filename)

                        if block is None:
                            raise RuntimeError(
                                "Файловый блок не найден"
                            )

                        button = block.locator("button").filter(
                            has_text=re.compile(
                                r"Скачать файл",
                                re.IGNORECASE
                            )
                        ).first

                        if button.count() == 0:
                            raise RuntimeError(
                                "Кнопка скачивания не найдена"
                            )

                        size = download_with_fallback(
                            page,
                            button,
                            output_path
                        )

                        progress_items[key] = {
                            "status": "success",
                            "filename": filename,
                            "size": size
                        }

                        completed += 1

                        print("УСПЕШНО:", filename)
                        print("Размер:", size, "байт")

                    except Exception as error:
                        progress_items[key] = {
                            "status": "error",
                            "reason": clean_error(error)
                        }

                        failed += 1

                        print("ОШИБКА:", filename)
                        print(clean_error(error))

                    save_json(PROGRESS_FILE, progress)
                    time.sleep(DOWNLOAD_PAUSE)

        finally:
            print()
            print("Закрываем браузер...")
            context.close()

    statuses = [
        item.get("status")
        for item in progress_items.values()
    ]

    print()
    print("=" * 65)
    print("ПОВТОРНАЯ ЗАГРУЗКА ЗАВЕРШЕНА")
    print("=" * 65)
    print("Успешно обработано сейчас:", completed)
    print("Не удалось скачать сейчас:", failed)
    print()
    print("Всего успешных файлов:", statuses.count("success"))
    print("Всего ошибок:", statuses.count("error"))
    print("Материалы:", OUTPUT_DIR)
    print("Прогресс:", PROGRESS_FILE)


if __name__ == "__main__":
    main()
