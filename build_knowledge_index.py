"""Build a unified semantic index from all collected LXP topic pages and files.

Run from the project root:
    python build_knowledge_index.py

The script uses the local Ollama embedding model only. It never contacts New LXP.
It reuses vectors from the previous rag_index.json and resumes interrupted builds.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent
TOPICS_FILE = ROOT / "topic_texts" / "all_topic_texts.json"
MATERIALS_FILE = ROOT / "combined_learning_materials.json"
INDEX_FILE = ROOT / "rag_index.json"
PROGRESS_FILE = ROOT / "rag_index_build_progress.json"
REPORT_FILE = ROOT / "knowledge_index_report.json"

OLLAMA_URL = os.getenv("LXP_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
EMBED_MODEL = os.getenv("LXP_EMBED_MODEL", "nomic-embed-text")
CHUNK_SIZE = 1800
CHUNK_OVERLAP = 250
SAVE_EVERY = 20


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_text(text: str) -> list[str]:
    text = re.sub(r"\r\n?", "\n", text or "").strip()
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            candidates = [
                text.rfind("\n\n", start + CHUNK_SIZE // 2, end),
                text.rfind("\n", start + CHUNK_SIZE // 2, end),
                text.rfind(". ", start + CHUNK_SIZE // 2, end),
                text.rfind("; ", start + CHUNK_SIZE // 2, end),
            ]
            boundary = max(candidates)
            if boundary > start:
                end = boundary + (2 if text[boundary:boundary + 2] in ("\n\n", ". ", "; ") else 1)
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def source_for_material(material: dict) -> list[dict]:
    sources = material.get("sources") or []
    return [s for s in sources if isinstance(s, dict)]


def collect_documents() -> tuple[list[dict], dict]:
    documents: list[dict] = []
    topic_count = material_count = 0

    topic_rows = safe_read_json(TOPICS_FILE, [])
    if not isinstance(topic_rows, list):
        topic_rows = []
    for row in topic_rows:
        if not isinstance(row, dict) or row.get("status") != "success":
            continue
        text = str(row.get("text") or "").strip()
        if not text:
            continue
        discipline = str(row.get("discipline_name") or "Неизвестная дисциплина")
        topic = str(row.get("topic_name") or row.get("page_title") or "Без названия")
        documents.append({
            "text": text,
            "discipline": discipline,
            "topic": topic,
            "filename": "",
            "source_path": str(row.get("text_file") or ""),
            "topic_url": str(row.get("topic_url") or ""),
            "discipline_url": str(row.get("discipline_url") or ""),
            "source_kind": "topic_page",
        })
        topic_count += 1

    dataset = safe_read_json(MATERIALS_FILE, {})
    materials = dataset.get("materials", []) if isinstance(dataset, dict) else []
    for material in materials:
        if not isinstance(material, dict):
            continue
        text = str(material.get("text") or "").strip()
        status = material.get("status")
        if not text or status not in {"extracted", "success"}:
            continue
        sources = source_for_material(material)
        if not sources:
            sources = [{}]
        # One material may be linked to more than one topic; retain each linkage.
        seen_links = set()
        for source in sources:
            discipline = str(source.get("discipline_name") or "Архив")
            topic = str(source.get("topic_name") or material.get("filename") or "Без названия")
            link_key = (discipline, topic, source.get("topic_url", ""))
            if link_key in seen_links:
                continue
            seen_links.add(link_key)
            documents.append({
                "text": text,
                "discipline": discipline,
                "topic": topic,
                "filename": str(source.get("filename") or material.get("filename") or ""),
                "source_path": str(source.get("source_path") or ""),
                "topic_url": str(source.get("topic_url") or ""),
                "discipline_url": str(source.get("discipline_url") or ""),
                "source_kind": "file_material",
            })
            material_count += 1

    stats = {
        "topic_pages_included": topic_count,
        "material_links_included": material_count,
        "documents_total": len(documents),
        "topic_text_characters": sum(len(d["text"]) for d in documents if d["source_kind"] == "topic_page"),
        "material_text_characters": sum(len(d["text"]) for d in documents if d["source_kind"] == "file_material"),
    }
    return documents, stats


def make_records(documents: list[dict]) -> list[dict]:
    records: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for doc in documents:
        for number, chunk in enumerate(split_text(doc["text"]), start=1):
            # Remove exact duplicate chunks only within the same course topic.
            key = (doc["discipline"].casefold(), doc["topic"].casefold(), digest(chunk))
            if key in seen:
                continue
            seen.add(key)
            records.append({
                "text": chunk,
                "chunk_number": number,
                "discipline": doc["discipline"],
                "topic": doc["topic"],
                "filename": doc["filename"],
                "source_path": doc["source_path"],
                "topic_url": doc["topic_url"],
                "discipline_url": doc["discipline_url"],
                "source_kind": doc["source_kind"],
                "text_hash": digest(chunk),
            })
    return records


def get_embedding(client: httpx.Client, text: str) -> list[float]:
    response = client.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=180.0,
    )
    response.raise_for_status()
    vector = response.json().get("embedding")
    if not isinstance(vector, list) or not vector:
        raise RuntimeError("Ollama вернула пустой embedding-вектор.")
    return vector


def save_json_atomic(path: Path, value: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)


def main() -> int:
    if not TOPICS_FILE.exists():
        print(f"[ОШИБКА] Не найден файл: {TOPICS_FILE}")
        return 1
    if not MATERIALS_FILE.exists():
        print(f"[ОШИБКА] Не найден файл: {MATERIALS_FILE}")
        return 1

    try:
        with httpx.Client(trust_env=False) as client:
            tags_response = client.get(f"{OLLAMA_URL}/api/tags", timeout=10)
            tags_response.raise_for_status()
            model_names = {
                item.get("name", "") for item in tags_response.json().get("models", [])
            }
            if not any(n == EMBED_MODEL or n.split(":")[0] == EMBED_MODEL.split(":")[0] for n in model_names):
                print(f"[ОШИБКА] В Ollama не найдена модель эмбеддингов: {EMBED_MODEL}")
                return 1

            documents, stats = collect_documents()
            records = make_records(documents)
            if not records:
                print("[ОШИБКА] Не найдено текстовых материалов для индексации.")
                return 1

            # Reuse old vectors and progress from previous interrupted runs.
            vector_cache: dict[str, list[float]] = {}
            for candidate in (INDEX_FILE, PROGRESS_FILE):
                old = safe_read_json(candidate, [])
                if isinstance(old, list):
                    for row in old:
                        if not isinstance(row, dict):
                            continue
                        text = str(row.get("text") or "")
                        vector = row.get("embedding")
                        if text and isinstance(vector, list) and vector:
                            vector_cache[digest(text)] = vector

            print("=" * 64)
            print("ПОСТРОЕНИЕ ЕДИНОЙ БАЗЫ ЗНАНИЙ LXP AI")
            print("=" * 64)
            print(f"Страниц тем: {stats['topic_pages_included']}")
            print(f"Связей файлов с темами: {stats['material_links_included']}")
            print(f"Фрагментов для индекса: {len(records)}")
            print(f"Уже имеющихся векторов для повторного использования: {len(vector_cache)}")

            done = 0
            started = time.time()
            for i, record in enumerate(records, start=1):
                vector = vector_cache.get(record["text_hash"])
                if vector is None:
                    vector = get_embedding(client, record["text"])
                    vector_cache[record["text_hash"]] = vector
                record["embedding"] = vector
                done += 1
                if i % SAVE_EVERY == 0 or i == len(records):
                    save_json_atomic(PROGRESS_FILE, records[:i])
                    elapsed = max(time.time() - started, 0.001)
                    print(f"\rГотово: {i}/{len(records)} | {i/elapsed:.1f} фрагм./сек.", end="", flush=True)

            save_json_atomic(INDEX_FILE, records)
            if PROGRESS_FILE.exists():
                PROGRESS_FILE.unlink()
            stats.update({
                "chunks_total": len(records),
                "embedding_dimensions": len(records[0]["embedding"]),
                "embedding_model": EMBED_MODEL,
                "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
            save_json_atomic(REPORT_FILE, stats)
            print("\n\n[ГОТОВО] Единый индекс сохранён.")
            print(f"Файл: {INDEX_FILE}")
            print(f"Фрагментов: {len(records)}")
            print(f"Отчёт: {REPORT_FILE}")
            return 0
    except Exception as exc:
        print(f"\n[ОШИБКА] {type(exc).__name__}: {exc}")
        print("Прогресс сохранён; повторный запуск продолжит работу с уже готовыми векторами.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
