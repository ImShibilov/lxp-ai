
import json
import sys

import rag


def diagnose(question):
    print("=" * 70)
    print("ДИАГНОСТИКА RAG-ПОИСКА")
    print("=" * 70)
    print(f"\nВопрос: {question}")

    if not rag.INDEX_FILE.exists():
        print("\nОШИБКА: rag_index.json не найден.")
        return

    with open(rag.INDEX_FILE, "r", encoding="utf-8") as file:
        index = json.load(file)

    print(f"Всего фрагментов в индексе: {len(index)}")
    print("\nПолучаю embedding вопроса...")

    query_vector = rag.get_embedding(question)

    results = []

    for record in index:
        score = rag.cosine_similarity(
            query_vector,
            record["embedding"]
        )
        results.append((score, record))

    results.sort(key=lambda item: item[0], reverse=True)

    # Оставляем лучший фрагмент каждой темы
    unique_topics = {}
    
    for score, record in results:
        key = (
            record.get("discipline", ""),
            record.get("topic", "")
        )

        if key not in unique_topics:
            unique_topics[key] = (score, record)

    unique_results = sorted(
        unique_topics.values(),
        key=lambda item: item[0],
        reverse=True
    )

    threshold = rag.MIN_SIMILARITY
    above = sum(
        1 for score, _ in unique_results
        if score >= threshold
    )

    print(f"\nПорог текущего поиска: {threshold}")
    print(f"Уникальных тем: {len(unique_results)}")
    print(f"Тем выше порога: {above}")

    print("\n" + "=" * 70)
    print("ТОП-10 НАИБОЛЕЕ РЕЛЕВАНТНЫХ ТЕМ")
    print("=" * 70)

    for number, (score, record) in enumerate(
        unique_results[:10], start=1
    ):
        status = "ПРОХОДИТ ПОРОГ" if score >= threshold else "НИЖЕ ПОРОГА"

        print(f"\n{'-' * 70}")
        print(f"{number}. Сходство: {score:.4f} — {status}")
        print(f"Дисциплина: {record.get('discipline', '')}")
        print(f"Тема: {record.get('topic', '')}")
        print(f"Файл: {record.get('filename', '')}")
        print(f"Фрагмент №: {record.get('chunk_number', '')}")

        if record.get("topic_url"):
            print(f"Ссылка: {record['topic_url']}")

        print("\nСОДЕРЖАНИЕ ФРАГМЕНТА:")
        print(record.get("text", "")[:700])

    print("\n" + "=" * 70)
    print("ДИАГНОСТИКА ЗАВЕРШЕНА")
    print("=" * 70)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = "Что такое HDFS и для чего он используется?"

    try:
        diagnose(question)
    except Exception as error:
        print(f"\nОШИБКА ДИАГНОСТИКИ: {error}")
        raise
