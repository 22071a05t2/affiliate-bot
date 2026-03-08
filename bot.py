"""
Telegram Affiliate Auto-Forward Bot
- Monitors source deal channels
- Injects Amazon Associates tag into links
- Forwards image + text + affiliate links to your channel
- Runs 24/7 FREE on Railway (no paid APIs needed)
"""

import asyncio
import logging
import os
import re
import urllib.parse

import requests
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.types import MessageMediaPhoto, MessageMediaDocument

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger(__name__)

API_ID          = int(os.environ["TELEGRAM_API_ID"])
API_HASH        = os.environ["TELEGRAM_API_HASH"]
SESSION_STRING  = os.environ["TELEGRAM_SESSION"]
MY_CHANNEL      = os.environ["MY_CHANNEL"]
SOURCE_CHANNELS = [c.strip() for c in os.environ["SOURCE_CHANNELS"].split(",")]
AMAZON_TAG      = os.environ["AMAZON_TAG"]
POST_FOOTER     = os.environ.get("POST_FOOTER", "🛒 Buy via our link to support us!")
POST_DELAY      = int(os.environ.get("POST_DELAY", "3"))

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

URL_REGEX    = re.compile(r"https?://[^\s\)\]>\"']+", re.IGNORECASE)
AMAZON_REGEX = re.compile(r"(amazon\.in|amazon\.com|amzn\.to|amzn\.in)", re.IGNORECASE)

def extract_urls(text):
    return URL_REGEX.findall(text or "")

def is_amazon(url):
    return bool(AMAZON_REGEX.search(url))

def inject_amazon_tag(url):
    try:
        if "amzn.to" in url or "amzn.in" in url:
            resp = requests.head(url, allow_redirects=True, timeout=8)
            url = resp.url
        parsed = urllib.parse.urlparse(url)
        params = urllib.parse.parse_qs(parsed.query)
        params["tag"] = [AMAZON_TAG]
        params.pop("ref", None)
        params.pop("linkCode", None)
        new_query = urllib.parse.urlencode(params, doseq=True)
        return parsed._replace(query=new_query).geturl()
    except Exception as e:
        log.warning(f"Amazon inject failed: {e}")
        return url

def process_text(text):
    if not text:
        return text
    modified = text
    for url in extract_urls(text):
        if is_amazon(url):
            modified = modified.replace(url, inject_amazon_tag(url))
    if POST_FOOTER:
        modified = modified.rstrip() + f"\n\n{POST_FOOTER}"
    return modified

@client.on(events.NewMessage(chats=SOURCE_CHANNELS))
async def on_new_deal(event):
    message = event.message
    text = message.text or message.caption or ""
    log.info(f"New deal from {event.chat_id}: {text[:60]}...")
    if not text and not message.media:
        return
    final_text = process_text(text) if text else POST_FOOTER
    await asyncio.sleep(POST_DELAY)
    try:
        if message.media and isinstance(message.media, (MessageMediaPhoto, MessageMediaDocument)):
            media_path = await message.download_media(file="/tmp/deal_media")
            await client.send_message(MY_CHANNEL, final_text, file=media_path, parse_mode="markdown")
            if media_path and os.path.exists(media_path):
                os.remove(media_path)
        else:
            await client.send_message(MY_CHANNEL, final_text, parse_mode="markdown", link_preview=True)
        log.info(f"✅ Posted to {MY_CHANNEL}")
    except Exception as e:
        log.error(f"Failed to post: {e}")

async def main():
    log.info("🤖 Bot starting...")
    log.info(f"📢 Posting to  : {MY_CHANNEL}")
    log.info(f"👀 Monitoring  : {SOURCE_CHANNELS}")
    log.info(f"🏷️  Amazon tag  : {AMAZON_TAG}")
    await client.start()
    log.info("✅ Bot is live! Watching for deals...")
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
