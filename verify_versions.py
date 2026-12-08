
import hashlib
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MANIFEST = BASE_DIR / "versions" / "manifest.jsonl"


def calculate_sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def main():
    print("=" * 60)
    print("LXP AI — ПРОВЕРКА ЦЕЛОСТНОСТИ АРХИВА")
    print("=" * 60)

    if not MANIFEST.exists():
        print("ОШИБКА: манифест не найден.")
        return

    checked = 0
    missing = 0
    corrupted = 0
    invalid = 0
    unique_versions = set()

    with MANIFEST.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)

                relative_path = record.get("content_path")
                expected_hash = record.get("sha256")
                resource_type = record.get("resource_type")
                resource_id = record.get("resource_id")

                if not all((
                    relative_path,
                    expected_hash,
                    resource_type,
                    resource_id,
                )):
                    invalid += 1
                    print(
                        f"Некорректная запись: строка {line_number}"
                    )
                    continue

                path = BASE_DIR / relative_path

                if not path.exists():
                    missing += 1
                    print(f"Файл отсутствует: {relative_path}")
                    continue

                actual_hash = calculate_sha256(path)

                if actual_hash != expected_hash:
                    corrupted += 1
                    print(f"Хеш не совпадает: {relative_path}")
                    continue

                unique_versions.add((
                    resource_type,
                    resource_id,
                    expected_hash,
                ))

                checked += 1

            except Exception as error:
                invalid += 1
                print(
                    f"Ошибка строки {line_number}: {error}"
                )

    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТ ПРОВЕРКИ")
    print("=" * 60)

    print(f"Проверено файлов: {checked}")
    print(f"Отсутствует файлов: {missing}")
    print(f"Повреждено файлов: {corrupted}")
    print(f"Некорректных записей: {invalid}")
    print(f"Уникальных версий: {len(unique_versions)}")

    if missing == 0 and corrupted == 0 and invalid == 0:
        print("\nАРХИВ ПРОВЕРЕН УСПЕШНО.")
    else:
        print("\nОБНАРУЖЕНЫ ПРОБЛЕМЫ. Нужна диагностика.")


if __name__ == "__main__":
    main()
