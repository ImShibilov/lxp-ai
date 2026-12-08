
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROGRESS_FILE = BASE_DIR / "site_download_progress.json"

SENSITIVE_KEYS = (
    "url", "token", "cookie", "password",
    "session", "authorization", "fingerprint"
)

ERROR_KEYS = (
    "error", "exception", "message",
    "reason", "status"
)

DISPLAY_KEYS = (
    "discipline_name",
    "topic_name",
    "filename",
    "file_name",
    "error",
    "exception",
    "message",
    "reason",
    "status",
)


def is_error_record(data):
    if not isinstance(data, dict):
        return False

    for key, value in data.items():
        key_lower = str(key).lower()

        if "error" in key_lower or "exception" in key_lower:
            if value:
                return True

        if key_lower == "status":
            if str(value).lower() in (
                "error", "failed", "failure"
            ):
                return True

    return False


def walk(data, path="root"):
    if isinstance(data, dict):
        if is_error_record(data):
            yield path, data

        for key, value in data.items():
            yield from walk(value, f"{path}.{key}")

    elif isinstance(data, list):
        for index, value in enumerate(data):
            yield from walk(value, f"{path}[{index}]")


def main():
    if not PROGRESS_FILE.exists():
        print("Файл прогресса не найден:", PROGRESS_FILE)
        return

    with open(PROGRESS_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    errors = list(walk(data))

    print("=" * 65)
    print("АНАЛИЗ ОШИБОК СКАЧИВАНИЯ")
    print("=" * 65)

    print("Файл:", PROGRESS_FILE.name)
    print("Найдено записей с ошибками:", len(errors))

    if not errors:
        print("\nНе удалось автоматически определить записи ошибок.")
        print("Тип корневых данных:", type(data).__name__)

        if isinstance(data, dict):
            print("Ключи верхнего уровня:", list(data.keys()))

        elif isinstance(data, list) and data:
            print("Тип первой записи:", type(data[0]).__name__)

            if isinstance(data[0], dict):
                print("Ключи первой записи:", list(data[0].keys()))

        return

    for number, (path, record) in enumerate(errors, 1):
        print("\n" + "-" * 65)
        print(f"ОШИБКА {number}")
        print("Расположение:", path)

        shown = False

        for key, value in record.items():
            key_lower = str(key).lower()

            if any(secret in key_lower for secret in SENSITIVE_KEYS):
                continue

            if key_lower in DISPLAY_KEYS or any(
                item in key_lower for item in ERROR_KEYS
            ):
                if isinstance(value, (str, int, float, bool)):
                    print(f"{key}: {value}")
                    shown = True

        if not shown:
            print("Поля записи:", list(record.keys()))

    print("\n" + "=" * 65)
    print("АНАЛИЗ ЗАВЕРШЁН")
    print("=" * 65)


if __name__ == "__main__":
    main()
