
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

with open(BASE_DIR / "disciplines.json", "r", encoding="utf-8") as f:
    disciplines = json.load(f)

with open(BASE_DIR / "all_topics.json", "r", encoding="utf-8") as f:
    topics = json.load(f)

found_urls = {
    topic.get("discipline_url")
    for topic in topics
}

print("=" * 60)
print("ПРОВЕРКА ДИСЦИПЛИН БЕЗ НАЙДЕННЫХ ТЕМ")
print("=" * 60)

empty = []

for discipline in disciplines:
    url = discipline.get("url")

    if url not in found_urls:
        empty.append(discipline)

for item in empty:
    print("\nДисциплина:", item.get("name"))
    print("Ссылка:", item.get("url"))

print("\n" + "=" * 60)
print("Всего дисциплин:", len(disciplines))
print("Дисциплин с темами:", len(found_urls))
print("Дисциплин без тем:", len(empty))
