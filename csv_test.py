import csv

file_path = "downloads/test_5_отчёт_проверки_каталога.csv"

with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
    reader = csv.reader(file, delimiter=";")

    for row in reader:
        print(row)