# Используем официальный образ Playwright (уже содержит Python и все браузерные зависимости)
FROM mcr.microsoft.com/playwright/python:v1.42.0-jammy

# Устанавливаем утилиту dos2unix и зависимости для OpenCV
RUN apt-get update && apt-get install -y \
    dos2unix \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

# Создаем рабочую директорию
WORKDIR /app

# Копируем requirements и устанавливаем зависимости Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь код проекта в контейнер
COPY . .

# Исправляем невидимые символы переноса строк Windows (CRLF -> LF) и даем права
RUN dos2unix start.sh && chmod +x start.sh

# Указываем команду для запуска
CMD ["./start.sh"]
