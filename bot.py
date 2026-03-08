source ~/myenv/bin/activate
python3 -c "
import asyncio
from telethon.sync import TelegramClient
from telethon.sessions import StringSession
async def main():
    api_id = input('API ID: ').strip()
    api_hash = input('API Hash: ').strip()
    async with TelegramClient(StringSession(), int(api_id), api_hash) as client:
        print('SESSION STRING:')
        print(client.session.save())
asyncio.run(main())
"
```
It prints a long string — copy it carefully.

**Step 2 — On Railway dashboard → Variables → add:**
```
TELEGRAM_SESSION = paste the long string here
