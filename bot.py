import os
import requests
import asyncio
from datetime import datetime, timezone
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TelegramError
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# ================== CONFIG ==================

def minutes(x):
    return x * 60

BASE_INTERVAL = minutes(1)        # Check every 20 minutes
RANDOM_JITTER = minutes(1)         # Random ±7 minutes

TOKEN = "BOT-TOKEN-GOES-HERE"

# 👉 MULTIPLE GROUPS HERE
GROUP_CHAT_IDS = [
    -1003377914943,
    -1003372550559,
    -1002800796816
]

ETHERSCAN_API_KEY = "ETHER-SCAN-API-KEY"
MIN_ETH = 0.2
MAX_ETH = 100.0 

LAST_FILE = "last_tx.txt"
CONTRACT = "CONTRACT-ADDRESS-TO-DISPLAY-GOES-HERE"
DESTINATION = "Binance Official Mining Pool (Address ***666666)"

# =============================================

bot = Bot(token=TOKEN)

# ----------------- Last TX -----------------
def get_last_tx():
    if os.path.exists(LAST_FILE):
        with open(LAST_FILE, "r") as f:
            return f.read().strip()
    return ""

def save_last_tx(tx_hash):
    with open(LAST_FILE, "w") as f:
        f.write(tx_hash)

# ----------------- Build message -----------------
def build_message(tx, block_number):
    value_eth = int(tx["value"], 16) / 1e18
    tx_hash = tx["hash"]
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    from_addr = tx['from']

    message = (
        f"<b>Deposit Detected</b>\n"
        f"<b>Block Height:</b> {block_number}\n"
        f"<b>Time:</b> {timestamp}\n"
        f"<b>Source:</b> {from_addr}\n"
        f"<b>Destination:</b> {DESTINATION}\n"
        f"<b>Amount:</b> {value_eth:.6f} ETH (Ethereum)\n"
        f"<b>Contract Address:</b> <code>{CONTRACT}</code>\n"
        f"<b>Status:</b> Success\n"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("learn more", url=f"https://osaswebdev.vercel.app")],
        [InlineKeyboardButton("view my portfolio", url=f"https://osaswebdev.vercel.app")]
    ])

    return message, keyboard

# ----------------- Check latest block -----------------
async def check_and_post():
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Checking latest block...")

    url = "https://api.etherscan.io/v2/api"
    params = {
        "chainid": "1",
        "module": "proxy",
        "action": "eth_getBlockByNumber",
        "tag": "latest",
        "boolean": "true",
        "apikey": ETHERSCAN_API_KEY
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        data = resp.json()
        if "result" not in data or data["result"] is None:
            print("   Invalid block or rate-limited")
            return

        block = data["result"]
        block_number = int(block["number"], 16)
        txs = block["transactions"]
        print(f"   Block #{block_number:,} | {len(txs)} txs")

    except Exception as e:
        print(f"   Request failed: {e}")
        return

    last_tx = get_last_tx()

    for tx in reversed(txs):
        if not tx.get("to"):
            continue

        value_eth = int(tx["value"], 16) / 1e18
        
        # 👉 Check both MIN and MAX thresholds
        if value_eth < MIN_ETH or value_eth > MAX_ETH:
            continue

        tx_hash = tx["hash"]

        if tx_hash == last_tx:
            return  # Already posted

        message, keyboard = build_message(tx, block_number)

        # 👉 Broadcast to all groups
        for chat_id in GROUP_CHAT_IDS:
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode="HTML",
                    disable_web_page_preview=False,
                    reply_markup=keyboard
                )
                print(f"   ✅ Posted ETH transfer to {chat_id}!")
            except TelegramError as e:
                print(f"   Telegram error for {chat_id}: {e}")

        save_last_tx(tx_hash)
        return

# ----------------- Main -----------------
async def main():
    if os.path.exists(LAST_FILE):
        os.remove(LAST_FILE)
        print("Tracking reset — next transfer will post immediately.")

    scheduler = AsyncIOScheduler()

    scheduler.add_job(
        check_and_post,
        'interval',
        seconds=BASE_INTERVAL,
        jitter=RANDOM_JITTER
    )

    scheduler.start()
    print(f"ETH Transfer Bot started. Checking every {BASE_INTERVAL//60} minutes with ±{RANDOM_JITTER//60} minute random…")
    print(f"Monitoring transfers between {MIN_ETH} and {MAX_ETH} ETH")

    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    asyncio.run(main())