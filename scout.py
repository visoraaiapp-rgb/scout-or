def telegram(text):
    url = "https://api.telegram.org/bot" + env("TELEGRAM_BOT_TOKEN") + "/sendMessage"
    http(url, "POST", {"Content-Type": "application/json"},
         {"chat_id": env("TELEGRAM_CHAT_ID"), "text": text})
