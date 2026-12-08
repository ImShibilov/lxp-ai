import json
import re
import time
import hashlib
from pathlib import Path
from collections import defaultdict

from playwright.sync_api import sync_playwright


BASE_DIR = Path(__file__).resolve().parent

INVENTORY_FILE = BASE_DIR / "site_file_inventory.json"
OUTPUT_DIR = BASE_DIR / "downloads_site"
PROGRESS_FILE = BASE_DIR / "site_download_progress.json"

BROWSER_DIR = BASE_DIR / "browser_data"

PAGE_TIMEOUT = 60000
PAGE_PAUSE = 1.0
DOWNLOAD_PAUSE = 0.7

FILES_WAIT_TIMEOUT = 12000
DOWNLOAD_ATTEMPTS = 2

# Cookie-баннер обрабатываем один раз за запуск.
cookie_refused = False


def refuse_cookie_banner(page):
    """
    Отказывается от необязательных cookie.
    Кнопка согласия никогда не нажимается автоматически.
    """
    global cookie_refused

    if cookie_refused:
        return

    try:
        banner = page.locator(".css-388pcc")

        if banner.count() == 0 or not banner.is_visible():
            cookie_refused = True
            return

        decline_button = banner.get_by_role(
            "button",
            name="Отказаться",
            exact=True
        )

        if decline_button.count() > 0 and decline_button.is_visible():
            decline_button.click(timeout=10000)
            page.wait_for_timeout(700)
            cookie_refused = True
            print("Cookie banner: optional cookies refused.")
        else:
            # Fail closed: do not click any other button.
            print("Cookie banner found, decline button not found; no choice was made.")

    except Exception as error:
        print(f"Cookie banner handling error: {type(error).__name__}")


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


def load_inventory():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        records = data

    elif isinstance(data, dict):
        records = None

        for key in ("files", "items", "inventory", "results"):
            if isinstance(data.get(key), list):
                records = data[key]
                break

        if records is None:
            raise ValueError(
                "Не удалось определить список файлов в inventory."
            )
    else:
        raise ValueError("Неизвестная структура inventory.")

    result = []

    for item in records:
        if not isinstance(item, dict):
            continue

        if not item.get("topic_url") or not item.get("filename"):
            continue

        result.append(item)

    return result


def load_progress():
    if not PROGRESS_FILE.exists():
        return {"items": {}}

    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, dict) and isinstance(
            data.get("items"), dict
        ):
            return data

    except Exception as error:
        print("Не удалось прочитать прогресс:", type(error).__name__)

    return {"items": {}}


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

    topic_id = short_hash(item.get("topic_url", topic))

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

    extension = path.suffix.lower()

    if extension == ".pdf":
        with open(path, "rb") as file:
            if not file.read(8).startswith(b"%PDF-"):
                return False, "Не подтверждена сигнатура PDF"

    return True, "OK"


def clean_error(error):
    """
    Убирает URL из текста ошибки, чтобы случайно
    не записать адреса ресурсов в журнал прогресса.
    """
    message = str(error)

    message = re.sub(
        r"https?://\S+",
        "[URL скрыт]",
        message
    )

    return f"{type(error).__name__}: {message[:400]}"


def wait_for_expected_files(page, items):
    """
    Ждёт появления всех ожидаемых файловых блоков.
    Если часть блоков не появилась, не останавливает
    загрузчик: найденные файлы всё равно будут обработаны.
    """

    expected_names = [
        str(item["filename"])
        for item in items
    ]

    try:
        page.wait_for_function(
            """
            (names) => {
                const blocks = Array.from(
                    document.querySelectorAll(
                        "[data-editor-file-name]"
                    )
                );

                const found = new Set(
                    blocks.map(block =>
                        block.getAttribute("data-editor-file-name")
                    )
                );

                return names.every(name => found.has(name));
            }
            """,
            arg=expected_names,
            timeout=FILES_WAIT_TIMEOUT
        )

    except Exception:
        # Тайм-аут не означает, что все блоки отсутствуют.
        # Ниже каждый файл проверяется отдельно.
        pass


def find_file_block(page, filename):
    blocks = page.locator("[data-editor-file-url]")

    for index in range(blocks.count()):
        block = blocks.nth(index)

        try:
            block_name = block.get_attribute(
                "data-editor-file-name",
                timeout=3000
            )

            if block_name == filename:
                return block

        except Exception:
            continue

    return None


def find_download_button(block):
    return block.locator("button").filter(
        has_text=re.compile(r"Скачать файл", re.IGNORECASE)
    ).first


def perform_download(page, button, output_path):
    """
    Скачивает файл с повторной попыткой.
    Сохраняет его сначала во временный файл,
    проверяет и только затем переносит в итоговое место.
    """

    last_error = None

    temporary_path = output_path.with_name(
        output_path.stem
        + ".download"
        + output_path.suffix
    )

    for attempt in range(1, DOWNLOAD_ATTEMPTS + 1):
        try:
            if temporary_path.exists():
                temporary_path.unlink()

            button.wait_for(
                state="visible",
                timeout=10000
            )

            button.scroll_into_view_if_needed(
                timeout=10000
            )

            if not button.is_enabled():
                raise RuntimeError(
                    "Кнопка скачивания отключена"
                )

            with page.expect_download(
                timeout=PAGE_TIMEOUT
            ) as download_info:

                button.click(
                    timeout=15000
                )

            download = download_info.value

            download.save_as(str(temporary_path))

            valid, message = check_file(temporary_path)

            if not valid:
                if temporary_path.exists():
                    temporary_path.unlink()

                return False, message, 0

            size = temporary_path.stat().st_size

            temporary_path.replace(output_path)

            return True, "OK", size

        except Exception as error:
            last_error = error

            if temporary_path.exists():
                try:
                    temporary_path.unlink()
                except Exception:
                    pass

            if attempt < DOWNLOAD_ATTEMPTS:
                print(
                    "Повторная попытка скачивания:",
                    attempt + 1
                )

                try:
                    button.scroll_into_view_if_needed(
                        timeout=5000
                    )
                except Exception:
                    pass

                page.wait_for_timeout(1500)

    return False, clean_error(last_error), 0


def main():
    if not INVENTORY_FILE.exists():
        print("Не найден site_file_inventory.json")
        return

    OUTPUT_DIR.mkdir(exist_ok=True)

    records = load_inventory()
    progress = load_progress()

    # Группируем файлы по URL темы.
    topics = defaultdict(list)

    for item in records:
        topics[item["topic_url"]].append(item)

    total_files = len(records)
    completed = 0
    skipped = 0
    failed = 0

    print("=" * 65)
    print("УНИВЕРСАЛЬНОЕ СКАЧИВАНИЕ МАТЕРИАЛОВ NEW LXP")
    print("=" * 65)
    print("Файлов в инвентаризации:", total_files)
    print("Страниц с файлами:", len(topics))
    print("Папка сохранения:", OUTPUT_DIR)
    print()

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_DIR),
            headless=False,
            accept_downloads=True
        )

        page = context.new_page()

        try:
            for topic_number, (topic_url, items) in enumerate(
                topics.items(), start=1
            ):
                first = items[0]

                print()
                print("-" * 65)
                print(
                    f"СТРАНИЦА {topic_number}/{len(topics)}"
                )
                print("Дисциплина:", first.get("discipline_name"))
                print("Тема:", first.get("topic_name"))
                print("Файлов на странице:", len(items))

                # СНАЧАЛА проверяем локальные файлы.
                # Если всё уже скачано и исправно, сайт не открываем.
                pending_items = []

                for item in items:
                    key = make_item_key(item)
                    filename = item["filename"]
                    output_path = make_output_path(item)
                    previous = progress["items"].get(key, {})

                    if (
                        previous.get("status") == "success"
                        and output_path.exists()
                    ):
                        valid, _ = check_file(output_path)

                        if valid:
                            print("Уже скачан:", filename)
                            skipped += 1
                            continue

                    # Если файл существует и исправен, но записи
                    # об успехе нет, восстанавливаем её в журнале.
                    if output_path.exists():
                        valid, _ = check_file(output_path)

                        if valid:
                            progress["items"][key] = {
                                "status": "success",
                                "filename": filename,
                                "size": output_path.stat().st_size
                            }

                            skipped += 1
                            print(
                                "Файл уже существует:",
                                filename
                            )

                            save_json(PROGRESS_FILE, progress)
                            continue

                    pending_items.append(item)

                if not pending_items:
                    print(
                        "Все файлы темы уже на месте. "
                        "Страница сайта не открывается."
                    )
                    continue

                print(
                    "Требуют скачивания или повторной проверки:",
                    len(pending_items)
                )

                # Открываем сайт только если есть недостающие файлы.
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

                    # Даём React время на первичную отрисовку.
                    page.wait_for_timeout(1200)

                    # Обрабатываем баннер до поиска и нажатия кнопок.
                    refuse_cookie_banner(page)

                    # Ждём только те файлы, которые действительно нужны.
                    wait_for_expected_files(page, pending_items)

                    blocks = page.locator(
                        "[data-editor-file-url]"
                    )

                    print(
                        "Файловых блоков на странице:",
                        blocks.count()
                    )

                except Exception as error:
                    print(
                        "Ошибка открытия страницы:",
                        clean_error(error)
                    )

                    # Не трогаем записи уже скачанных файлов.
                    # Ошибку записываем только для недостающих.
                    for item in pending_items:
                        key = make_item_key(item)

                        progress["items"][key] = {
                            "status": "error",
                            "reason": (
                                "Ошибка открытия страницы: "
                                + clean_error(error)
                            )
                        }

                        failed += 1

                    save_json(PROGRESS_FILE, progress)
                    continue

                for item in pending_items:
                    key = make_item_key(item)
                    filename = item["filename"]
                    output_path = make_output_path(item)

                    # Повторно проверяем файл перед скачиванием:
                    # это защищает от лишней загрузки, если он
                    # появился после предварительной проверки.
                    if output_path.exists():
                        valid, _ = check_file(output_path)

                        if valid:
                            progress["items"][key] = {
                                "status": "success",
                                "filename": filename,
                                "size": output_path.stat().st_size
                            }

                            skipped += 1
                            print(
                                "Файл уже существует:",
                                filename
                            )

                            save_json(PROGRESS_FILE, progress)
                            continue

                    # Ищем блок только для нужного файла.
                    selected_block = find_file_block(
                        page,
                        filename
                    )

                    # Если блок не найден, даём странице ещё
                    # немного времени и повторяем поиск.
                    if selected_block is None:
                        print(
                            "Блок пока не найден, повторная проверка:",
                            filename
                        )

                        page.wait_for_timeout(2000)

                        selected_block = find_file_block(
                            page,
                            filename
                        )

                    if selected_block is None:
                        print("Файловый блок не найден:", filename)

                        progress["items"][key] = {
                            "status": "error",
                            "reason": (
                                "Файловый блок не найден "
                                "после повторной проверки"
                            )
                        }

                        failed += 1
                        save_json(PROGRESS_FILE, progress)
                        continue

                    button = find_download_button(
                        selected_block
                    )

                    if button.count() == 0:
                        print(
                            "Кнопка скачивания не найдена:",
                            filename
                        )

                        progress["items"][key] = {
                            "status": "error",
                            "reason": (
                                "Кнопка скачивания не найдена"
                            )
                        }

                        failed += 1
                        save_json(PROGRESS_FILE, progress)
                        continue

                    print("Скачивание:", filename)

                    success, message, size = perform_download(
                        page,
                        button,
                        output_path
                    )

                    if success:
                        progress["items"][key] = {
                            "status": "success",
                            "filename": filename,
                            "size": size
                        }

                        completed += 1

                        print(
                            "СОХРАНЁН:",
                            filename,
                            "|",
                            size,
                            "байт"
                        )

                    else:
                        progress["items"][key] = {
                            "status": "error",
                            "reason": message
                        }

                        failed += 1

                        print(
                            "ОШИБКА СКАЧИВАНИЯ:",
                            filename
                        )
                        print(message)

                    save_json(PROGRESS_FILE, progress)

                    time.sleep(DOWNLOAD_PAUSE)

                time.sleep(PAGE_PAUSE)

        finally:
            print("\nЗакрываем браузер...")
            context.close()

    # Итоговая статистика по всему журналу.
    statuses = [
        item.get("status")
        for item in progress["items"].values()
    ]

    successful_total = statuses.count("success")
    error_total = statuses.count("error")

    print()
    print("=" * 65)
    print("СКАЧИВАНИЕ ЗАВЕРШЕНО")
    print("=" * 65)
    print("Файлов в инвентаризации:", total_files)
    print("Успешно скачано за этот запуск:", completed)
    print("Пропущено:", skipped)
    print("Ошибок за этот запуск:", failed)
    print()
    print(
        "Всего успешно зарегистрировано:",
        successful_total
    )
    print("Всего ошибок в журнале:", error_total)
    print()
    print("Материалы:", OUTPUT_DIR)
    print("Прогресс:", PROGRESS_FILE)


if __name__ == "__main__":
    main()