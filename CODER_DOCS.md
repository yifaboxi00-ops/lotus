# 📡 API Документация для подключения к Lotus Screenshot Generator

Добро пожаловать! Это API предназначено для автоматической генерации скриншотов чеков Media Expert и экранов Заметок iOS. 

API возвращает **готовые изображения в бинарном виде** (JPEG/PNG), которые можно сразу отправлять пользователю в Telegram/Discord, не сохраняя на диск.

Вам не нужно устанавливать тяжелые библиотеки (Playwright, Pillow, OpenCV) — вся отрисовка происходит на стороне сервера.

---

## 🔑 Авторизация

Для всех запросов на генерацию требуется передавать специальный заголовок с вашим секретным ключом:

```http
X-Api-Key: ВАШ_СЕКРЕТНЫЙ_КЛЮЧ
```

> **Важно:** Базовый URL сервера (домен или IP) и ваш личный `X-Api-Key` запросите у администратора (владельца сервера).

---

## 📋 Эндпоинты

### 1. Генерация чека Media Expert
Генерирует качественный скан чека с заданным товаром и ценой.

**Запрос:**
- **Метод:** `POST`
- **Путь:** `/generate/receipt`
- **Заголовки:**
  - `X-Api-Key`: `<ваш_ключ>`
  - `Content-Type`: `application/json`

**Тело запроса (JSON):**
```json
{
  "product": "Samsung Galaxy S24 Ultra",
  "price": "5499.99"
}
```
*Примечание: `product` до 60 символов. `price` можно передавать в любом виде (например, "5499" или "5 499,99").*

**Ответ:**
- **200 OK** — Успешно. В теле ответа лежат сырые байты картинки (`Content-Type: image/jpeg`).
- **401** — Неверный ключ авторизации.
- **422** — Ошибка в переданных параметрах (например, слишком длинное название).

---

### 2. Генерация Чеков 1, 2 и 3 (A4 MediaMarkt)
Генерирует скан полноразмерного чека на листе А4. Есть три разных шаблона (`check1`, `check2`, `check3`), все принимают одинаковые параметры.

**Запрос:**
- **Метод:** `POST`
- **Пути:** 
  - `/generate/check1`
  - `/generate/check2`
  - `/generate/check3`
- **Заголовки:**
  - `X-Api-Key`: `<ваш_ключ>`
  - `Content-Type`: `application/json`

**Тело запроса (JSON):**
```json
{
  "product": "Apple AirPods Pro",
  "price": "499.00",
  "address": "Media Markt\n11105 Berlin\nMmarkt 40",
  "order_date": "23.09.2023",
  "delivery_date": "25.09.2023"
}
```
*Примечание: `address` поддерживает переносы строк `\n`.*

**Ответ:**
- **200 OK** — Успешно. Сырые байты картинки (`Content-Type: image/jpeg`).
- **422** — Ошибка параметров.

---

### 3. Генерация Заметки iOS
Генерирует скриншот экрана заметок на iPhone.

**Запрос:**
- **Метод:** `POST`
- **Путь:** `/generate/note`
- **Заголовки:**
  - `X-Api-Key`: `<ваш_ключ>`
  - `Content-Type`: `application/json`

**Тело запроса (JSON):**
```json
{
  "name": "Jan Kowalski",
  "account": "PL61 1090 1014 0000 0712 1981 2874"
}
```

**Ответ:**
- **200 OK** — Успешно. В теле ответа лежат сырые байты картинки (`Content-Type: image/png`).
- **401** — Неверный ключ авторизации.

---

## 💻 Готовые примеры кода (Copy-Paste)

### Пример на Python (с использованием `httpx` и `aiogram 3.x`)

Для работы понадобится только `httpx` (`pip install httpx`).

```python
import httpx
from aiogram.types import BufferedInputFile

API_URL = "http://<АДРЕС_СЕРВЕРА>"
API_KEY = "ВАШ_СЕКРЕТНЫЙ_КЛЮЧ"

HEADERS = {
    "X-Api-Key": API_KEY,
    "Content-Type": "application/json",
}

async def generate_receipt(product: str, price: str) -> bytes:
    """Делает запрос к API и возвращает байты изображения."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{API_URL}/generate/receipt",
            headers=HEADERS,
            json={"product": product, "price": price},
        )
        resp.raise_for_status() # Вызовет ошибку, если статус не 200
        return resp.content

# Пример использования внутри хэндлера aiogram:
# async def my_handler(message: Message):
#     wait_msg = await message.answer("⏳ Генерирую чек...")
#     
#     img_bytes = await generate_receipt("iPhone 15", "4000")
#     photo = BufferedInputFile(img_bytes, filename="receipt.jpg")
#     
#     await message.answer_photo(photo, caption="✅ Чек готов!")
#     await wait_msg.delete()
```

### Пример на JavaScript / Node.js (`axios`)

```javascript
const axios = require('axios');

const API_URL = 'http://<АДРЕС_СЕРВЕРА>';
const API_KEY = 'ВАШ_СЕКРЕТНЫЙ_КЛЮЧ';

async function generateReceipt(product, price) {
    const response = await axios.post(
        `${API_URL}/generate/receipt`,
        { product, price },
        {
            headers: {
                'X-Api-Key': API_KEY,
                'Content-Type': 'application/json',
            },
            responseType: 'arraybuffer', // Важно: просим вернуть сырые байты
            timeout: 30000,
        }
    );
    // Преобразуем ответ в Buffer, который можно сразу кидать в Telegram
    return Buffer.from(response.data); 
}

// Пример с node-telegram-bot-api:
// const imgBuffer = await generateReceipt("iPhone", "3500");
// bot.sendPhoto(chatId, imgBuffer, { caption: "Ваш чек!" });
```

---
*Если у вас есть вопросы по формату ответов или требуется добавить новые поля — обратитесь к владельцу сервера.*
