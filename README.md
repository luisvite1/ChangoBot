# Changobot
Bot Telegram para prevención y reducción de daños por alcohol.

## Deploy (Render)
1. Añadir variables de entorno TELEGRAM_TOKEN y OPENAI_API_KEY.
2. Crear Background Worker en Render apuntando al repo.
3. Start command: python bot.py

## Local (desarrollo)
setx TELEGRAM_TOKEN "..."
setx OPENAI_API_KEY "..."
python bot.py