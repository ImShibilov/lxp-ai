from pptx import Presentation

file_path = "downloads/test_4_Big_Data_Тема_2_4_Форматы_данных_10_слайдов_v7.pptx"

presentation = Presentation(file_path)

print("Количество слайдов:", len(presentation.slides))

for number, slide in enumerate(presentation.slides, start=1):
    print(f"\n========== СЛАЙД {number} ==========")

    for shape in slide.shapes:
        if shape.has_text_frame:
            text = shape.text.strip()

            if text:
                print(text)