# Каталог основных файлов

## Сбор New LXP
- `disciplines_test.py` — сбор дисциплин (историческое имя скрипта; это не только unit-test).
- `all_topics_test.py`, `topics_test.py`, `topic_test.py` — этапы обнаружения и проверки тем.
- `collect_topic_texts.py` — сбор текстового содержимого страниц.
- `topic_inspect_all.py`, `inspect_projects.py`, `inspect_download_button_dom.py` — исследовательские/диагностические инструменты DOM.
- `scan_site_files.py`, `download_site_files.py` — инвентаризация и скачивание файлов.
- `retry_failed_downloads.py` — повторная обработка неудачных скачиваний.

## Извлечение и база знаний
- `extract_site_materials.py` — извлечение текста из файлов New LXP.
- `extract_archives.py`, `extract_archive_materials.py` — работа с учебными архивами.
- `merge_learning_materials.py` — объединение материалов в `combined_learning_materials.json`.
- `repair_pdf_text.py` — исправление извлечённого PDF-текста.
- `prepare_dataset.py`, `extract_all.py` — вспомогательная подготовка наборов данных.

## AI / поиск
- `rag.py` — исходная CLI-реализация RAG и создание исходного векторного индекса.
- `web_search.py` — исходный поисковый fallback.
- `app/services/answer_service.py` — оптимизированный сервис поиска/ответа для веб-приложения.
- `app/main.py` — локальный FastAPI сервер.
- `web/` — подключённый браузерный интерфейс.

## Синхронизация и версии
- `sync_manager.py` — сравнение снимков собранных дисциплин, тем и текстов.
- `version_manager.py` — неизменяемый архив версий; в этой поставке исправлен путь на `downloads_site` и исключено повторное архивирование одинаковых байтов.
- `verify_versions.py` — проверка архива версий.

## Контроль качества
- `audit_combined_dataset.py` — аудит объединённой базы.
- `audit_learning_data.py`, `full_project_audit.py` — дополнительные аудиты.
- `diagnose_*.py`, `inspect_*.py`, `check_*.py`, `*_test.py` — диагностика и проверочные/исследовательские скрипты; это не обязательные шаги запуска приложения.
- `tests/` — новые автоматические тесты backend и базовых гарантий.

## Основные данные
- `disciplines.json` — дисциплины.
- `all_topics.json` — темы.
- `topic_texts/all_topic_texts.json` — тексты страниц.
- `site_file_inventory.json` — найденные файлы сайта.
- `site_download_progress.json` — статусы загрузки.
- `downloads_site/` — материалы сайта.
- `archive_extracted/` — извлечённые учебные архивы.
- `combined_learning_materials.json` — объединённая база.
- `rag_index.json` — векторный индекс.
- `versions/` — архив версий.
- `sync_data/` — снимок состояния и история изменений.
