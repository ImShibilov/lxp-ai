
import sys
import time
from ddgs import DDGS


REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

MAX_CONTENT_LENGTH = 14000


def extract_page_text(url):
    """
    Загрузка произвольных URL отключена в целях безопасности.
    Используем только поисковые сниппеты: это исключает SSRF
    через редиректы и подмену DNS со стороны результатов поиска.
    """
    return ""


def search_web(query, max_results=5):
    print(f"\nПоиск в интернете: {query}\n", flush=True)

    for attempt in range(1, 4):
        try:
            print(f"Попытка {attempt}/3...", flush=True)

            results = DDGS(timeout=30).text(
                query,
                region="ru-ru",
                max_results=max_results,
                backend="auto"
            )

            if not results:
                print("Поиск не вернул результатов.")
                continue

            formatted_results = []

            for number, item in enumerate(results, start=1):
                result = {
                    "title": item.get("title", "Без названия"),
                    "url": item.get("href", ""),
                    "snippet": item.get("body", ""),
                    "content": ""
                }

                print(f"{number}. {result['title']}")
                print(f"   Ссылка: {result['url']}")
                print(f"   Описание: {result['snippet']}")

                # Полная загрузка страницы отключена: используем только сниппет.
                result["content"] = ""
                print("   Используется краткий поисковый фрагмент.")

                print()

                formatted_results.append(result)

            return formatted_results

        except Exception as error:
            print(f"Ошибка попытки {attempt}: {error}", flush=True)

            if attempt < 3:
                time.sleep(2)

    print("Не удалось получить результаты после трёх попыток.")
    return []


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Пример: python web_search.py "Кто создал Python?"')
        sys.exit(1)

    question = " ".join(sys.argv[1:])
    search_web(question)
