
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


# ============================================================
# LXP AI — МЕНЕДЖЕР ВЕРСИЙ УЧЕБНЫХ МАТЕРИАЛОВ
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

TOPICS_FILE = BASE_DIR / "all_topics.json"
TOPIC_TEXTS_FILE = BASE_DIR / "topic_texts" / "all_topic_texts.json"
DOWNLOADS_DIR = BASE_DIR / "downloads_site"

VERSIONS_DIR = BASE_DIR / "versions"
CONTENT_DIR = VERSIONS_DIR / "content"
PAGES_DIR = CONTENT_DIR / "pages"
FILES_DIR = CONTENT_DIR / "files"

MANIFEST_FILE = VERSIONS_DIR / "manifest.jsonl"


# Возможные названия полей в JSON
URL_FIELDS = (
    "topic_url",
    "discipline_url",
    "source_url",
    "url",
    "href",
    "link",
)

TEXT_FIELDS = (
    "text",
    "page_text",
    "body_text",
    "full_text",
    "content",
    "body",
    "extracted_text",
)

NAME_FIELDS = (
    "topic_name",
    "discipline_name",
    "name",
    "title",
    "topic",
)

STATUS_FIELDS = (
    "status",
    "collection_status",
    "text_status",
)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(value):
    """Безопасное имя для папок и файлов Windows."""
    value = str(value or "unknown")
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", "_", value.strip())
    return value[:100] or "unknown"


def load_json(path):
    if not path.exists():
        print(f"ОШИБКА: файл не найден: {path}")
        return None

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except Exception as error:
        print(f"ОШИБКА чтения {path.name}: {error}")
        return None


def first_value(record, fields):
    for field in fields:
        value = record.get(field)

        if isinstance(value, str) and value.strip():
            return value.strip()

    return None


def normalize_url(url):
    if not isinstance(url, str):
        return ""

    return url.strip().rstrip("/")


def collect_topic_metadata(data):
    """Создаёт справочник тем по URL."""
    result = {}

    if not isinstance(data, list):
        return result

    for item in data:
        if not isinstance(item, dict):
            continue

        url = normalize_url(first_value(item, URL_FIELDS))

        if not url:
            continue

        result[url] = {
            "topic_name": item.get("topic_name", ""),
            "discipline_name": item.get("discipline_name", ""),
            "discipline_url": item.get("discipline_url", ""),
            "topic_url": url,
        }

    return result


def walk_dicts(value):
    """Рекурсивно обходит JSON и возвращает словари."""
    if isinstance(value, dict):
        yield value

        for child in value.values():
            yield from walk_dicts(child)

    elif isinstance(value, list):
        for child in value:
            yield from walk_dicts(child)


def extract_page_records(data, topic_metadata):
    """Находит тексты учебных страниц в JSON."""
    records = []
    seen = set()

    for item in walk_dicts(data):
        text = first_value(item, TEXT_FIELDS)

        if not text or len(text.strip()) < 20:
            continue

        url = normalize_url(first_value(item, URL_FIELDS))
        name = first_value(item, NAME_FIELDS)

        # Если URL не указан непосредственно в записи,
        # пробуем найти его среди вложенных полей.
        if not url:
            continue

        metadata = topic_metadata.get(url, {})

        status = first_value(item, STATUS_FIELDS)

        # Не архивируем явно неудачные результаты сбора.
        if status:
            bad_statuses = (
                "error",
                "failed",
                "failure",
                "not_found",
            )

            if status.lower() in bad_statuses:
                continue

        text_hash = sha256_bytes(text.encode("utf-8"))

        unique_key = (url, text_hash)

        if unique_key in seen:
            continue

        seen.add(unique_key)

        records.append({
            "resource_type": "page",
            "resource_id": sha256_bytes(url.encode("utf-8")),
            "source_url": url,
            "topic_url": url,
            "topic_name": (
                metadata.get("topic_name")
                or name
                or "Без названия"
            ),
            "discipline_name": metadata.get(
                "discipline_name", ""
            ),
            "discipline_url": metadata.get(
                "discipline_url", ""
            ),
            "content": text,
        })

    return records


def load_existing_versions():
    """Загружает хеши уже сохранённых версий."""
    existing = set()

    if not MANIFEST_FILE.exists():
        return existing

    with MANIFEST_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            try:
                record = json.loads(line)

                resource_type = record.get("resource_type")
                resource_id = record.get("resource_id")
                content_hash = record.get("sha256")

                if resource_type and resource_id and content_hash:
                    existing.add((
                        resource_type,
                        resource_id,
                        content_hash,
                    ))

            except json.JSONDecodeError:
                print("ПРЕДУПРЕЖДЕНИЕ: повреждённая строка manifest пропущена.")

    return existing


def save_version(
    resource_type,
    resource_id,
    filename,
    content_bytes,
    metadata,
    existing_versions,
):
    """Сохраняет новую версию, не перезаписывая старые."""
    content_hash = sha256_bytes(content_bytes)

    unique_key = (
        resource_type,
        resource_id,
        content_hash,
    )

    if unique_key in existing_versions:
        return "duplicate"

    extension = Path(filename).suffix.lower()

    if not extension:
        extension = ".bin"

    if resource_type == "page":
        target_dir = PAGES_DIR / resource_id
    else:
        target_dir = FILES_DIR / resource_id

    target_dir.mkdir(parents=True, exist_ok=True)

    target_path = target_dir / f"{content_hash}{extension}"

    # Если файл с таким хешем уже существует,
    # повторно записывать его не нужно.
    if not target_path.exists():
        target_path.write_bytes(content_bytes)

    manifest_record = {
        "resource_type": resource_type,
        "resource_id": resource_id,
        "name": filename,
        "sha256": content_hash,
        "captured_at": now_iso(),
        "content_path": str(
            target_path.relative_to(BASE_DIR)
        ),
        "size_bytes": len(content_bytes),
        **metadata,
    }

    with MANIFEST_FILE.open("a", encoding="utf-8") as file:
        file.write(
            json.dumps(
                manifest_record,
                ensure_ascii=False,
            ) + "\n"
        )

    existing_versions.add(unique_key)

    return "saved"


def archive_pages(existing_versions):
    print("\n" + "=" * 60)
    print("АРХИВИРОВАНИЕ ТЕКСТОВ УЧЕБНЫХ СТРАНИЦ")
    print("=" * 60)

    topics_data = load_json(TOPICS_FILE)
    texts_data = load_json(TOPIC_TEXTS_FILE)

    if topics_data is None or texts_data is None:
        print("Не удалось загрузить исходные JSON-файлы.")
        return 0, 0

    topic_metadata = collect_topic_metadata(topics_data)
    records = extract_page_records(
        texts_data,
        topic_metadata,
    )

    saved = 0
    duplicates = 0

    print(f"Найдено текстовых записей: {len(records)}")

    for index, record in enumerate(records, start=1):
        content = record.pop("content")

        metadata = {
            "source_url": record["source_url"],
            "topic_url": record["topic_url"],
            "topic_name": record["topic_name"],
            "discipline_name": record["discipline_name"],
            "discipline_url": record["discipline_url"],
            "content_type": "text/plain",
        }

        result = save_version(
            resource_type="page",
            resource_id=record["resource_id"],
            filename="page.txt",
            content_bytes=content.encode("utf-8"),
            metadata=metadata,
            existing_versions=existing_versions,
        )

        if result == "saved":
            saved += 1
        else:
            duplicates += 1

        if index % 50 == 0 or index == len(records):
            print(
                f"Обработано страниц: {index}/{len(records)}"
            )

    return saved, duplicates


def archive_downloaded_files(existing_versions):
    print("\n" + "=" * 60)
    print("АРХИВИРОВАНИЕ СКАЧАННЫХ ФАЙЛОВ")
    print("=" * 60)

    if not DOWNLOADS_DIR.exists():
        print("Папка downloads_site не найдена.")
        return 0, 0

    saved = 0
    duplicates = 0
    processed = 0
    seen_content_hashes = set()

    for path in DOWNLOADS_DIR.rglob("*"):
        if not path.is_file():
            continue

        # Не архивируем временные и системные файлы.
        if path.name.startswith("~$"):
            continue

        if path.suffix.lower() in (".tmp", ".part", ".crdownload"):
            continue

        try:
            content_bytes = path.read_bytes()

            if not content_bytes:
                continue

            content_hash = sha256_bytes(content_bytes)
            if content_hash in seen_content_hashes:
                duplicates += 1
                continue
            seen_content_hashes.add(content_hash)

            relative_path = path.relative_to(DOWNLOADS_DIR)
            relative_name = str(relative_path)

            resource_id = sha256_bytes(
                relative_name.encode("utf-8")
            )

            metadata = {
                "source_url": "",
                "local_source_path": str(relative_path),
                "content_type": path.suffix.lower().lstrip(".")
                    or "unknown",
                "discipline_name": "",
                "topic_name": "",
            }

            result = save_version(
                resource_type="file",
                resource_id=resource_id,
                filename=path.name,
                content_bytes=content_bytes,
                metadata=metadata,
                existing_versions=existing_versions,
            )

            processed += 1

            if result == "saved":
                saved += 1
            else:
                duplicates += 1

        except Exception as error:
            print(f"Ошибка файла {path.name}: {error}")

    print(f"Проверено файлов: {processed}")

    return saved, duplicates


def main():
    print("=" * 60)
    print("LXP AI — МЕНЕДЖЕР ВЕРСИЙ")
    print("=" * 60)

    # Создаём структуру архива.
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    FILES_DIR.mkdir(parents=True, exist_ok=True)
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)

    existing_versions = load_existing_versions()

    print(
        "Уже зарегистрировано версий: "
        f"{len(existing_versions)}"
    )

    page_saved, page_duplicates = archive_pages(
        existing_versions
    )

    file_saved, file_duplicates = archive_downloaded_files(
        existing_versions
    )

    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТ АРХИВИРОВАНИЯ")
    print("=" * 60)

    print(f"Новых версий страниц: {page_saved}")
    print(f"Страниц без изменений: {page_duplicates}")
    print(f"Новых версий файлов: {file_saved}")
    print(f"Файлов без изменений: {file_duplicates}")

    print(
        "\nВсего новых версий: "
        f"{page_saved + file_saved}"
    )

    print(f"Манифест: {MANIFEST_FILE}")
    print(f"Архив: {CONTENT_DIR}")

    print("\nСтарые версии не перезаписываются.")
    print("Проверка завершена.")


if __name__ == "__main__":
    main()
