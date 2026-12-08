file_path = "downloads/test_1_csv_to_parquet.py"

with open(file_path, "r", encoding="utf-8") as file:
    content = file.read()

print("========== СОДЕРЖИМОЕ PYTHON-ФАЙЛА ==========")
print(content)

print("\n========== КОЛИЧЕСТВО СИМВОЛОВ ==========")
print(len(content))