from ddgs import DDGS

engines = ["auto", "google", "bing", "brave", "yandex"]

for engine in engines:
    print(f"\nПроверяю {engine}...", flush=True)

    try:
        results = DDGS(timeout=15).text(
            "Python programming language creator",
            max_results=2,
            backend=engine
        )

        print(f"УСПЕХ: {len(results)} результатов", flush=True)

        for item in results:
            print(item.get("title"), flush=True)
            print(item.get("href"), flush=True)

    except Exception as error:
        print(f"ОШИБКА: {error}", flush=True)

print("\nПроверка завершена.", flush=True)