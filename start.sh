#!/bin/bash

# Запускаем Telegram-бота в фоновом режиме (&)
python unified_bot.py &

# Запускаем API сервер на переднем плане (будет слушать PORT, назначенный Railway)
python api_server.py
