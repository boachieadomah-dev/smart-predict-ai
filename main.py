import os
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN")
ODDS_API_KEY = os.getenv("ODDS_API_KEY")

BASE_URL = "https://api.the-odds-api.com/v4"

SPORTS = {
    "football": ("soccer", "soccer_epl"),
    "basketball": ("basketball", "basketball_nba"),
    "tennis": ("tennis", "tennis_atp"),
    "hockey": ("icehockey", "icehockey_nhl"),
}

def get_events(category):
    if not ODDS_API_KEY:
        return []

    prefix, preferred = SPORTS[category]

    try:
        response = requests.get(
            f"{BASE_URL}/sports/",
            params={"apiKey": ODDS_API_KEY},
            timeout=20
        )
        response.raise_for_status()
        sports = response.json()

        keys = [
            s["key"] for s in sports
            if s.get("active")
            and s["key"].startswith(prefix)
        ]

        if preferred in keys:
            keys.remove(preferred)
            keys.insert(0, preferred)

        if not keys:
            return []

        response = requests.get(
            f"{BASE_URL}/sports/{keys[0]}/odds/",
            params={
                "apiKey": ODDS_API_KEY,
                "regions": "us",
                "markets": "h2h",
                "oddsFormat": "decimal"
            },
            timeout=20
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return []

def analyse_event(event):
    prices = {}

    for bookmaker in event.get("bookmakers", []):
        outcomes = bookmaker.get("markets", [{}])[0].get(
            "outcomes", []
        )

        valid = [
            o for o in outcomes
            if o.get("price", 0) > 1
        ]

        total = sum(1 / o["price"] for o in valid)

        if total:
            for outcome in valid:
                name = outcome["name"]
                probability = (1 / outcome["price"]) / total
                prices.setdefault(name, []).append(probability)

    if not prices:
        return None

    averages = {
        name: sum(values) / len(values)
        for name, values in prices.items()
    }

    best = max(averages, key=averages.get)

    return best, averages[best] * 100

def format_events(events):
    if not events:
        return "No odds available right now. Try again later."

    lines = []

    for event in events[:8]:
        result = analyse_event(event)

        if not result:
            continue

        pick, probability = result

        lines.append(
            f"⚽ {event.get('home_team')} vs "
            f"{event.get('away_team')}\n"
            f"Prediction: {pick}\n"
            f"Odds-implied probability: {probability:.1f}%\n"
            f"Start: {event.get('commence_time')}\n"
        )

    return "\n".join(lines) if lines else "No usable odds found."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🏆 SMART PREDICT AI\n\n"
        "Welcome! I analyse sports odds and probabilities.\n\n"
        "/today - Today's available matches\n"
        "/football - Football odds\n"
        "/basketball - Basketball odds\n"
        "/tennis - Tennis odds\n"
        "/hockey - Hockey odds\n"
        "/top5 - Strongest available picks\n"
        "/odds - How odds analysis works\n"
        "/help - Commands"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)

async def sport_command(update, context, category):
    await update.message.reply_text("🔎 Analysing available odds...")
    events = get_events(category)
    await update.message.reply_text(format_events(events))

async def football(update, context):
    await sport_command(update, context, "football")

async def basketball(update, context):
    await sport_command(update, context, "basketball")

async def tennis(update, context):
    await sport_command(update, context, "tennis")

async def hockey(update, context):
    await sport_command(update, context, "hockey")

async def today(update, context):
    await update.message.reply_text("🔎 Checking today's available odds...")
    results = []
    for category in SPORTS:
        events = get_events(category)
        if events:
            results.append(
                f"🏆 {category.upper()}\n{format_events(events[:3])}"
            )
    await update.message.reply_text(
        "\n\n".join(results) if results
        else "No available odds found."
    )

async def top5(update, context):
    await update.message.reply_text("🔎 Finding available picks...")
    picks = []

    for category in SPORTS:
        for event in get_events(category):
            result = analyse_event(event)
            if result:
                pick, probability = result
                picks.append(
                    (probability, category, event, pick)
                )

    picks.sort(reverse=True, key=lambda x: x[0])
    lines = []

    for probability, category, event, pick in picks[:5]:
        lines.append(
            f"{category.upper()}: "
            f"{event.get('home_team')} vs "
            f"{event.get('away_team')}\n"
            f"Pick: {pick} ({probability:.1f}%)"
        )

    await update.message.reply_text(
        "\n\n".join(lines) if lines else "No picks available."
    )

async def odds(update, context):
    await update.message.reply_text(
        "I compare bookmaker decimal odds and calculate "
        "normalized odds-implied probabilities.\n\n"
        "These are market estimates, not guaranteed "
        "winning probabilities."
    )

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("football", football))
    app.add_handler(CommandHandler("basketball", basketball))
    app.add_handler(CommandHandler("tennis", tennis))
    app.add_handler(CommandHandler("hockey", hockey))
    app.add_handler(CommandHandler("today", today))
    app.add_handler(CommandHandler("top5", top5))
    app.add_handler(CommandHandler("odds", odds))

    print("SMART PREDICT AI is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
