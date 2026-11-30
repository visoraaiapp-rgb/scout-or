import os, json, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

BASE = "https://demo-api-capital.backend-capital.com/api/v1"
EPIC = "GOLD"
RES = "MINUTE_5"
UA = "Mozilla/5.0"


def env(name):
    return os.environ[name].strip()


def http(url, method="GET", headers=None, body=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        txt = r.read().decode() or "{}"
        return json.loads(txt), r.headers


def telegram(text):
    url = "https://api.telegram.org/bot" + env("TELEGRAM_BOT_TOKEN") + "/sendMessage"
    try:
        http(url, "POST", {"Content-Type": "application/json"},
             {"chat_id": env("TELEGRAM_CHAT_ID"), "text": text})
    except urllib.error.HTTPError as e:
        print("TELEGRAM:", e.code, e.read().decode()[:300])
        raise


def login():
    body = {"identifier": env("CAPITAL_IDENTIFIER"),
            "password": env("CAPITAL_API_PASSWORD"),
            "encryptedPassword": False}
    _, h = http(BASE + "/session", "POST",
                {"X-CAP-API-KEY": env("CAPITAL_API_KEY"),
                 "Content-Type": "application/json"}, body)
    return {"X-CAP-API-KEY": env("CAPITAL_API_KEY"),
            "CST": h.get("CST"),
            "X-SECURITY-TOKEN": h.get("X-SECURITY-TOKEN")}


def ema(values, n):
    k = 2 / (n + 1)
    e = values[0]
    out = [e]
    for x in values[1:]:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def mid(p):
    return (p["bid"] + p["ask"]) / 2


def main():
    hdrs = login()
    data, _ = http(BASE + "/prices/" + EPIC + "?resolution=" + RES + "&max=100",
                   "GET", hdrs)
    candles = data["prices"][:-1]  # on enlève la bougie en cours
    closes = [mid(c["closePrice"]) for c in candles]
    highs = [mid(c["highPrice"]) for c in candles]
    lows = [mid(c["lowPrice"]) for c in candles]
    t = datetime.fromisoformat(candles[-1]["snapshotTimeUTC"]).replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        telegram("✅ Scout est connecté (compte DÉMO Capital.com).\n"
                 "Dernier prix de l'or : " + str(round(closes[-1], 2)) +
                 "\nBougie 5 min de " + t.strftime("%H:%M") + " UTC.")

    # Bougie trop ancienne (marché fermé ou pas de nouvelle bougie) : on ne dit rien
    if now - (t + timedelta(minutes=5)) > timedelta(minutes=6):
        return

    e9, e21 = ema(closes, 9), ema(closes, 21)
    trs = [max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
           for i in range(1, len(closes))]
    atr = sum(trs[-14:]) / 14
    price = closes[-1]

    if e9[-2] <= e21[-2] and e9[-1] > e21[-1]:
        side, stop, target = "ACHAT", price - 1.5 * atr, price + 3 * atr
    elif e9[-2] >= e21[-2] and e9[-1] < e21[-1]:
        side, stop, target = "VENTE", price + 1.5 * atr, price - 3 * atr
    else:
        return

    telegram("🟡 SIGNAL NON VALIDÉ (règle de test)\n"
             "Or (XAU/USD) - " + side + "\n"
             "Entrée : " + str(round(price, 2)) + "\n"
             "Stop : " + str(round(stop, 2)) + "\n"
             "Objectif : " + str(round(target, 2)) + "\n"
             "Règle : croisement EMA 9/21 sur 5 min\n"
             "Source : Capital.com démo, bougie de " + t.strftime("%H:%M") + " UTC\n"
             "Aucun ordre passé.")


try:
    main()
except Exception as e:
    try:
        telegram("⚠️ Scout : erreur, aucun signal envoyé.\n" + str(e)[:300])
    except Exception:
        pass
    raise
