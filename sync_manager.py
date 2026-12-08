
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

# Подключаем менеджер версий.
from version_manager import (
    load_existing_versions,
    archive_pages,
    archive_downloaded_files,
)


BASE_DIR = Path(__file__).resolve().parent

DISCIPLINES_FILE = BASE_DIR / "disciplines.json"
TOPICS_FILE = BASE_DIR / "all_topics.json"
TEXTS_FILE = BASE_DIR / "topic_texts" / "all_topic_texts.json"

SYNC_DIR = BASE_DIR / "sync_data"
STATE_FILE = SYNC_DIR / "current_state.json"
HISTORY_FILE = SYNC_DIR / "sync_history.jsonl"


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def load_json(path):
    if not path.exists():
        raise FileNotFoundError(
            f"Не найден файл: {path}"
        )

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = path.with_suffix(
        path.suffix + ".tmp"
    )

    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4
        )

    temp_path.replace(path)


def append_history(events):
    SYNC_DIR.mkdir(parents=True, exist_ok=True)

    with open(
        HISTORY_FILE,
        "a",
        encoding="utf-8"
    ) as file:
        for event in events:
            file.write(
                json.dumps(
                    event,
                    ensure_ascii=False
                ) + "\n"
            )


# ============================================================
# ПОСТРОЕНИЕ ТЕКУЩЕГО СОСТОЯНИЯ
# ============================================================

def build_current_state():
    disciplines = load_json(DISCIPLINES_FILE)
    topics = load_json(TOPICS_FILE)
    texts = load_json(TEXTS_FILE)

    discipline_state = {}

    # Дисциплины идентифицируем по URL.
    # Одинаковые названия с разными URL сохраняются отдельно.
    for discipline in disciplines:
        url = discipline.get("url")

        if not url:
            continue

        name = discipline.get(
            "name",
            "Без названия"
        )

        discipline_state[url] = {
            "name": name,
            "content_hash": sha256(name)
        }

    # Тексты связываем с темами по URL.
    text_by_url = {}

    for item in texts:
        url = item.get("topic_url")

        if url:
            text_by_url[url] = item

    topic_state = {}

    for topic in topics:
        url = topic.get("topic_url")

        if not url:
            continue

        name = topic.get(
            "topic_name",
            "Без названия"
        )

        discipline_url = topic.get(
            "discipline_url",
            ""
        )

        text_item = text_by_url.get(url)

        record = {
            "topic_name": name,
            "discipline_name": topic.get(
                "discipline_name",
                "Без названия"
            ),
            "discipline_url": discipline_url,
            "topic_url": url,
            "metadata_hash": sha256(
                name + "|" + discipline_url
            ),
            "text_hash": None,
            "text_status": "not_found"
        }

        if text_item:
            status = text_item.get(
                "status",
                "error"
            )

            record["text_status"] = status

            if status == "success":
                text = text_item.get("text", "")

                record["text_hash"] = sha256(text)

        topic_state[url] = record

    return {
        "created_at": now(),
        "disciplines": discipline_state,
        "topics": topic_state,
        "statistics": {
            "disciplines_count": len(discipline_state),
            "topics_count": len(topic_state),
            "texts_found": sum(
                1
                for item in topic_state.values()
                if item["text_status"] == "success"
            )
        }
    }


# ============================================================
# СРАВНЕНИЕ СОСТОЯНИЙ
# ============================================================

def compare_states(old_state, new_state):
    events = []

    old_disciplines = old_state.get(
        "disciplines",
        {}
    )

    new_disciplines = new_state["disciplines"]

    old_topics = old_state.get(
        "topics",
        {}
    )

    new_topics = new_state["topics"]

    timestamp = now()

    # --------------------------------------------------------
    # ДИСЦИПЛИНЫ
    # --------------------------------------------------------

    for url, current in new_disciplines.items():
        previous = old_disciplines.get(url)

        if previous is None:
            events.append({
                "date": timestamp,
                "type": "discipline_added",
                "name": current["name"],
                "url": url
            })

            continue

        # Восстановление ранее исчезнувшей дисциплины.
        if previous.get("missing"):
            events.append({
                "date": timestamp,
                "type": "discipline_restored",
                "name": current["name"],
                "url": url
            })

        if (
            previous.get("content_hash")
            != current.get("content_hash")
        ):
            events.append({
                "date": timestamp,
                "type": "discipline_changed",
                "old_name": previous.get("name"),
                "new_name": current["name"],
                "url": url
            })

    # Исчезновение дисциплин.
    # Повторное событие для уже отсутствующей дисциплины
    # не создаём.
    for url, previous in old_disciplines.items():
        if (
            url not in new_disciplines
            and not previous.get("missing")
        ):
            events.append({
                "date": timestamp,
                "type": "discipline_missing",
                "name": previous.get("name"),
                "url": url
            })

    # --------------------------------------------------------
    # ТЕМЫ
    # --------------------------------------------------------

    for url, current in new_topics.items():
        previous = old_topics.get(url)

        if previous is None:
            events.append({
                "date": timestamp,
                "type": "topic_added",
                "name": current["topic_name"],
                "discipline": current["discipline_name"],
                "url": url
            })

            continue

        # Восстановление ранее исчезнувшей темы.
        if previous.get("missing"):
            events.append({
                "date": timestamp,
                "type": "topic_restored",
                "name": current["topic_name"],
                "url": url
            })

        # Изменение метаданных темы.
        if (
            previous.get("metadata_hash")
            != current.get("metadata_hash")
        ):
            events.append({
                "date": timestamp,
                "type": "topic_metadata_changed",
                "old_name": previous.get("topic_name"),
                "new_name": current.get("topic_name"),
                "url": url
            })

        old_text_hash = previous.get("text_hash")
        new_text_hash = current.get("text_hash")

        # Изменение текста.
        if (
            current.get("text_status") == "success"
            and new_text_hash
            and old_text_hash
            and old_text_hash != new_text_hash
        ):
            events.append({
                "date": timestamp,
                "type": "topic_text_changed",
                "name": current["topic_name"],
                "discipline": current["discipline_name"],
                "url": url
            })

        # Текст появился впервые.
        elif (
            current.get("text_status") == "success"
            and not old_text_hash
        ):
            events.append({
                "date": timestamp,
                "type": "topic_text_added",
                "name": current["topic_name"],
                "url": url
            })

    # Исчезновение тем.
    # Уже архивированные темы повторно не регистрируем.
    for url, previous in old_topics.items():
        if (
            url not in new_topics
            and not previous.get("missing")
        ):
            events.append({
                "date": timestamp,
                "type": "topic_missing",
                "name": previous.get("topic_name"),
                "discipline": previous.get("discipline_name"),
                "url": url
            })

    return events


# ============================================================
# СОХРАНЕНИЕ СТАРЫХ ЗАПИСЕЙ В СОСТОЯНИИ
# ============================================================

def preserve_old_information(old_state, current):
    old_disciplines = old_state.get(
        "disciplines",
        {}
    )

    old_topics = old_state.get(
        "topics",
        {}
    )

    # Сохраняем предыдущие успешные хеши текста,
    # если новое извлечение завершилось ошибкой.
    for url, record in current["topics"].items():
        previous = old_topics.get(url)

        if not previous:
            continue

        if (
            record.get("text_status") != "success"
            and previous.get("text_hash")
        ):
            record["text_hash"] = previous["text_hash"]

    # Архивируем исчезнувшие дисциплины.
    # Не удаляем их из текущего состояния.
    for url, previous in old_disciplines.items():
        if url not in current["disciplines"]:
            if previous.get("missing"):
                archived = dict(previous)
            else:
                archived = dict(previous)
                archived["missing"] = True
                archived["missing_since"] = now()

            current["disciplines"][url] = archived

    # Архивируем исчезнувшие темы.
    for url, previous in old_topics.items():
        if url not in current["topics"]:
            if previous.get("missing"):
                archived = dict(previous)
            else:
                archived = dict(previous)
                archived["missing"] = True
                archived["missing_since"] = now()

            current["topics"][url] = archived


# ============================================================
# ИНТЕГРАЦИЯ С МЕНЕДЖЕРОМ ВЕРСИЙ
# ============================================================

def archive_current_versions():
    print("\n" + "=" * 65)
    print("СОХРАНЕНИЕ ВЕРСИЙ УЧЕБНЫХ МАТЕРИАЛОВ")
    print("=" * 65)

    existing_versions = load_existing_versions()

    print(
        "Уже зарегистрировано версий:",
        len(existing_versions)
    )

    # Архивируем тексты учебных страниц.
    pages_saved, pages_duplicates = archive_pages(
        existing_versions
    )

    # Архивируем скачанные материалы.
    files_saved, files_duplicates = (
        archive_downloaded_files(existing_versions)
    )

    print("\nРЕЗУЛЬТАТ АРХИВИРОВАНИЯ")

    print("Новых версий страниц:", pages_saved)
    print("Страниц без изменений:", pages_duplicates)

    print("Новых версий файлов:", files_saved)
    print("Файлов без изменений:", files_duplicates)

    total_saved = pages_saved + files_saved

    print("Всего новых версий:", total_saved)

    return {
        "pages_saved": pages_saved,
        "pages_duplicates": pages_duplicates,
        "files_saved": files_saved,
        "files_duplicates": files_duplicates,
        "total_saved": total_saved
    }


# ============================================================
# ОСНОВНОЙ ЗАПУСК
# ============================================================

def main():
    SYNC_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("LXP AI — МЕНЕДЖЕР СИНХРОНИЗАЦИИ")
    print("=" * 65)

    # ШАГ 1. Получаем актуальное состояние.
    current = build_current_state()

    stats = current["statistics"]

    print(
        "Обнаружено дисциплин:",
        stats["disciplines_count"]
    )

    print(
        "Обнаружено тем:",
        stats["topics_count"]
    )

    print(
        "Успешно собранных текстов:",
        stats["texts_found"]
    )

    # Защита от случайного пустого сбора.
    if stats["topics_count"] == 0:
        print(
            "\nОШИБКА: список тем пуст. "
            "Состояние и архив не обновлены."
        )
        return

    # ШАГ 2. Сохраняем версии материалов.
    # Если архивирование завершится ошибкой,
    # дальнейшее обновление состояния не выполняется.
    try:
        version_result = archive_current_versions()

    except Exception as error:
        print("\nОШИБКА АРХИВИРОВАНИЯ!")
        print(error)

        print(
            "Синхронизация остановлена. "
            "Текущее состояние не обновлено."
        )

        return

    # ШАГ 3. Первичная инициализация.
    if not STATE_FILE.exists():
        print("\nПервичная инициализация.")

        current["initialized_at"] = now()

        save_json(
            STATE_FILE,
            current
        )

        print(
            "Создан первоначальный снимок состояния."
        )

        print(
            "Это базовая точка отсчёта, "
            "а не новые изменения."
        )

        print("Новых версий в архиве:", version_result["total_saved"])
        print("Файл:", STATE_FILE)

        return

    # ШАГ 4. Сравниваем с предыдущим состоянием.
    old_state = load_json(STATE_FILE)

    events = compare_states(
        old_state,
        current
    )

    # ШАГ 5. Сохраняем историю изменений.
    if events:
        append_history(events)

    # ШАГ 6. Сохраняем информацию об исчезнувших
    # дисциплинах и темах.
    preserve_old_information(
        old_state,
        current
    )

    # ШАГ 7. Обновляем текущее состояние.
    save_json(
        STATE_FILE,
        current
    )

    # ШАГ 8. Отчёт.
    print("\n" + "=" * 65)
    print("РЕЗУЛЬТАТ СИНХРОНИЗАЦИИ")
    print("=" * 65)

    if not events:
        print("Изменений не обнаружено.")

    else:
        print(
            "Обнаружено событий:",
            len(events)
        )

        for event in events:
            print(
                f"- {event['type']}: "
                f"{event.get('name', event.get('new_name', ''))}"
            )

    print(
        "\nНовых версий материалов:",
        version_result["total_saved"]
    )

    print("\nТекущий снимок:", STATE_FILE)
    print("История изменений:", HISTORY_FILE)

    print("Проверка завершена.")


if __name__ == "__main__":
    main()
