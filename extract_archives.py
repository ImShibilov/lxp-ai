import json
import hashlib
import zipfile
import py7zr
from pathlib import Path, PurePosixPath, PureWindowsPath

ROOT = Path.cwd()
OUTPUT = ROOT / "archive_extracted"
OUTPUT.mkdir(exist_ok=True)

JOBS = [
    {
        "name": "01_docker_compose",
        "filename": "Docker_Compose_простой_урок_комплект.zip",
        "kind": "zip",
    },
    {
        "name": "02_cmps",
        "filename": "cmps.7z",
        "kind": "7z",
        "discipline": "Введение в DevSecOps",
    },
    {
        "name": "03_merch_shop_buggy",
        "filename": "merch_shop_buggy.7z",
        "kind": "7z",
        "discipline": "Тестирование. Проектирование тестов",
    },
]

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def safe_name(name):
    name = name.replace("\\", "/")
    posix = PurePosixPath(name)
    windows = PureWindowsPath(name)

    if posix.is_absolute() or windows.is_absolute() or windows.drive:
        raise ValueError(f"Недопустимый путь: {name}")

    if ".." in posix.parts:
        raise ValueError(f"Выход за пределы папки: {name}")

    if not name or name in (".", "./"):
        raise ValueError(f"Пустое имя: {name}")

    if any(part.lower() == ".env" for part in posix.parts):
        return None

    return posix

def find_archive(filename):
    found = list((ROOT / "downloads_site").rglob(filename))
    if not found:
        raise FileNotFoundError(f"Не найден архив: {filename}")

    # Одинаковые копии определяем по SHA256.
    unique = {}
    for path in found:
        unique.setdefault(sha256(path), path)

    if len(unique) > 1:
        raise RuntimeError(
            f"Найдены разные архивы с именем {filename}: "
            f"{len(unique)} разных SHA256"
        )

    return next(iter(unique.values()))

report = []

for job in JOBS:
    print("\n" + "=" * 65)
    print("АРХИВ:", job["filename"])

    source = find_archive(job["filename"])
    destination = OUTPUT / job["name"]

    if destination.exists() and any(destination.iterdir()):
        raise RuntimeError(
            f"Папка уже содержит файлы: {destination}. "
            "Останавливаюсь, чтобы ничего не перезаписать."
        )

    destination.mkdir(parents=True, exist_ok=True)

    extracted = []
    skipped = []

    if job["kind"] == "zip":
        with zipfile.ZipFile(
            source, "r", metadata_encoding="utf-8"
        ) as archive:
            total_size = 0

            for info in archive.infolist():
                if info.is_dir():
                    continue

                relative = safe_name(info.filename)

                if relative is None:
                    skipped.append(info.filename)
                    continue

                # Не извлекаем символические ссылки.
                unix_mode = (info.external_attr >> 16) & 0xFFFF
                if (unix_mode & 0o170000) == 0o120000:
                    skipped.append(info.filename)
                    continue

                if info.file_size > 100 * 1024 * 1024:
                    raise RuntimeError("Слишком большой файл в ZIP")

                total_size += info.file_size
                if total_size > 500 * 1024 * 1024:
                    raise RuntimeError("Превышен лимит размера ZIP")

                target = destination.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)

                if target.exists():
                    raise RuntimeError(f"Файл уже существует: {target}")

                with archive.open(info) as src, target.open("xb") as dst:
                    while True:
                        chunk = src.read(1024 * 1024)
                        if not chunk:
                            break
                        dst.write(chunk)

                extracted.append(str(target.relative_to(OUTPUT)))

    else:
        with py7zr.SevenZipFile(source, mode="r") as archive:
            names = archive.getnames()
            files = []

            # Отделяем файлы от папок.
            normalized = []
            for name in names:
                relative = safe_name(name)
                if relative is None:
                    skipped.append(name)
                    continue
                normalized.append((name, relative))

            all_parts = {str(p).rstrip("/") for _, p in normalized}

            for original, relative in normalized:
                current = str(relative).rstrip("/")
                is_directory = (
                    original.endswith("/")
                    or any(other.startswith(current + "/")
                           for other in all_parts if other != current)
                )

                if not is_directory:
                    files.append(original)

            if len(files) > 2000:
                raise RuntimeError("Слишком много файлов в архиве")

            # Извлекаем только проверенные файлы, без .env.
            archive.extract(path=destination, targets=files)

            for name in files:
                relative = safe_name(name)
                target = destination.joinpath(*relative.parts)

                if not target.is_file():
                    raise RuntimeError(f"Не найден извлечённый файл: {name}")

                extracted.append(str(target.relative_to(OUTPUT)))

    print("Исходный архив:", source)
    print("Извлечено файлов:", len(extracted))
    print("Пропущено:", len(skipped))

    for name in extracted:
        print(" +", name)

    for name in skipped:
        print(" - ПРОПУЩЕН:", name)

    report.append({
        "archive": job["filename"],
        "source": str(source),
        "sha256": sha256(source),
        "output_folder": str(destination),
        "extracted_files": extracted,
        "skipped_files": skipped,
        "extracted_count": len(extracted),
    })

report_path = OUTPUT / "archive_extraction_report.json"
report_path.write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("\n" + "=" * 65)
print("РАСПАКОВКА ЗАВЕРШЕНА")
print("Всего файлов:", sum(x["extracted_count"] for x in report))
print("Отчёт:", report_path)
