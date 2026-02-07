"""One-time interactive Telegram authentication script.

Run this ONCE locally to authorize the Telethon client:
    python scripts/telegram_auth.py

It will create a session file in the data/ directory that the bot uses.
"""

import asyncio
import os
import sys

from dotenv import load_dotenv
from telethon import TelegramClient

load_dotenv()


async def main():
    api_id = int(os.getenv("TELEGRAM_API_ID", "0"))
    api_hash = os.getenv("TELEGRAM_API_HASH", "")
    phone = os.getenv("TELEGRAM_PHONE", "")

    if not all([api_id, api_hash, phone]):
        print("ERROR: Set TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE in .env")
        sys.exit(1)

    os.makedirs("data", exist_ok=True)
    client = TelegramClient("data/telegram_session", api_id, api_hash)

    await client.connect()
    if not await client.is_user_authorized():
        await client.send_code_request(phone)
        code = input("Enter the Telegram code you received: ")
        try:
            await client.sign_in(phone, code)
        except Exception:
            password = input("Two-factor auth password: ")
            await client.sign_in(password=password)

    print("Telegram client authorized successfully!")
    print(f"Session file: data/telegram_session.session")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
