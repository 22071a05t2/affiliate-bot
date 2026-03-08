"""
╔══════════════════════════════════════════════════════════╗
║         TELEGRAM AFFILIATE AUTO-FORWARD BOT             ║
║   Amazon tag injection + forwards all deals to channel  ║
╚══════════════════════════════════════════════════════════╝
"""

import asyncio
import logging
import os
import re
import urllib.parse

import requests
from telethon import TelegramClient, events
from telethon.tl.types import MessageMediaPhoto, MessageMediaDocument

# ── Logging ───────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger(__name__)

# ── Config from environment variables ────────────────────
API_ID          = int(os.environ["TELEGRAM_API_ID"])
API_HASH        = os.environ["TELEGRAM_API_HASH"]
MY_CHANNEL      = os.environ["MY_CHANNEL"]          # e.g. @TechLabDeals
SOURCE_CHANNELS = [c.strip() for c in os.environ["SOURCE_CHANNELS"].split(",")]
AMAZON_TAG      = os.environ["AMAZON_TAG"]           # e.g. techlab-21
POST_FOOTER     = os.environ.get("POST_FOOTER", "")
POST_DELAY      = int(os.environ.get("POST_DELAY", "3"))

# ── Telethon client ───────────────────────────────────────
client = TelegramClient("affiliate_session", API_ID, API_HASH)

# ── URL regex ─────────────────────────────────────────────
URL_REGEX = re.compile(r"https?://[^\s\)\]>\"']+", re.IGNORECASE)
AMAZON_REGEX = re.compile(
    r"(amazon\.in|amazon\.com|amzn\.to|amzn\.in)", re.IGNORECASE
)


def extract_urls(text: str) -> list:
    return URL_REGEX.findall(text or "")


def is_amazon(url: str) -> bool:
    return bool(AMAZON_REGEX.search(url))


def inject_amazon_tag(url: str) -> str:
    """Expand short links and inject Associates tag."""
    try:
        # Expand amzn.to short links
        if "amzn.to" in url or "amzn.in" in url:
            resp = requests.head(url, allow_redirects=True, timeout=8)
            url = resp.url

        parsed = urllib.parse.urlparse(url)
        params = urllib.parse.parse_qs(parsed.query)
        params["tag"] = [AMAZON_TAG]
        params.pop("ref", None)
        params.pop("linkCode", None)
        new_query = urllib.parse.urlencode(params, doseq=True)
        new_url = parsed._replace(query=new_query).geturl()
        log.info(f"Amazon tag injected: {new_url}")
        return new_url
    except Exception as e:
        log.warning(f"Amazon inject failed: {e}")
        return url


def process_text(text: str) -> str:
    """Replace all Amazon links with tagged versions in message text."""
    if not text:
        return text

    urls = extract_urls(text)
    modified = text

    for url in urls:
        if is_amazon(url):
            new_url = inject_amazon_tag(url)
            modified = modified.replace(url, new_url)

    if POST_FOOTER:
        modified = modified.rstrip() + f"\n\n{POST_FOOTER}"

    return modified


@client.on(events.NewMessage(chats=SOURCE_CHANNELS))
async def on_new_deal(event):
    message = event.message
    text = message.text or message.caption or ""

    log.info(f"New message from {event.chat_id}: {text[:80]}...")

    new_text = process_text(text)

    await asyncio.sleep(POST_DELAY)

    try:
        if message.media and isinstance(
            message.media, (MessageMediaPhoto, MessageMediaDocument)
        ):
            media_path = await message.download_media(file="/tmp/deal_media")
            await client.send_message(
                MY_CHANNEL,
                new_text,
                file=media_path,
                parse_mode="markdown",
            )
            if media_path and os.path.exists(media_path):
                os.remove(media_path)
        else:
            await client.send_message(
                MY_CHANNEL,
                new_text,
                parse_mode="markdown",
                link_preview=True,
            )
        log.info(f"✅ Posted to {MY_CHANNEL}")
    except Exception as e:
        log.error(f"Failed to post: {e}")


async def main():
    log.info("🤖 Bot starting...")
    log.info(f"📢 Posting to: {MY_CHANNEL}")
    log.info(f"👀 Monitoring: {SOURCE_CHANNELS}")
    log.info(f"🏷️  Amazon tag: {AMAZON_TAG}")
    await client.start()
    log.info("✅ Bot is live!\n")
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
