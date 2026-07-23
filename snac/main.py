import os
import sys
import re
import asyncio
import logging
import traceback
from logging.handlers import RotatingFileHandler
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# Add parent directory to sys.path to reuse AIAgent and MastodonTool
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)

from mastodon_tools import MastodonTool
from ai_agent import AIAgent

# --- LOGGING SETUP ---
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        RotatingFileHandler("logs/snac_app.log", maxBytes=5*1024*1024, backupCount=3),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("Cuboid-Snac")
# ---------------------

load_dotenv(os.path.join(parent_dir, ".env"))

def clean_snac_html(content, bot_handle=None):
    """
    Cleans HTML for snac2. Snac2 handles mentions elegantly in metadata, 
    but the bot should still remove its own mention link from the reply content.
    """
    soup = BeautifulSoup(content, 'html.parser')
    
    if bot_handle:
        # snac2 mentions are often just <a> tags with the handle text
        clean_bot_handle = bot_handle.lstrip('@').split('@')[0]
        for a in soup.find_all('a'):
            if clean_bot_handle in a.get_text().lower():
                a.decompose()

    clean = soup.get_text(separator=' ').strip()
    # Strip leading mentions
    clean = re.sub(r'^(@[^\s]+\s*)+', '', clean).strip()
    return clean

def get_full_handle(account):
    """Snac2 uses acct for full handles (user@domain)."""
    return f"@{account['acct']}"

async def main():
    logger.info("Starting Cuboid Snac2 Agent...")
    mastodon = MastodonTool()
    ai = AIAgent()
    
    owners_raw = os.getenv("OWNER_HANDLES", "")
    owners = [o.strip() for o in owners_raw.split(",") if o.strip()]
    owners = [o if o.startswith("@") else f"@{o}" for o in owners]
    logger.info(f"Authorized owners: {owners}")

    me = None
    my_handle = None
    try:
        me = mastodon.mastodon.account_verify_credentials()
        # For snac2, the base URL is often the same as the instance
        instance_domain = os.getenv("MASTODON_API_BASE_URL", "").replace("https://", "").replace("http://", "").strip('/')
        my_handle = f"@{me['username']}@{instance_domain}"
        logger.info(f"Bot identified on snac2 as: {my_handle}")
    except Exception as e:
        logger.error(f"Failed to verify snac2 credentials: {e}")

    last_processed_id = None
    try:
        initial_notifs = mastodon.get_notifications()
        if initial_notifs:
            last_processed_id = initial_notifs[0]['id']
            logger.info(f"Snac2 notification tracking started at ID: {last_processed_id}")
    except Exception as e:
        logger.error(f"Could not initialize snac2 notification tracking: {e}")

    while True:
        try:
            # Polling notifications (snac2 standard)
            notifications = mastodon.mastodon.notifications(since_id=last_processed_id)
            for notification in reversed(notifications):
                notif_id = notification['id']
                if last_processed_id is None or notif_id > last_processed_id:
                    last_processed_id = notif_id

                notif_type = notification['type']
                account = notification['account']
                status = notification.get('status')
                
                # --- SNAC2 METADATA CHECK ---
                # snac2 clients (like snac itself or wafrn) often don't ping in text
                is_actually_mentioned = False
                if status and status.get('mentions'):
                    for m in status['mentions']:
                        if me and m['id'] == me['id']:
                            is_actually_mentioned = True
                            break
                # ----------------------------

                if (notif_type == 'mention' or is_actually_mentioned) and status:
                    visibility = status['visibility']
                    clean_content = clean_snac_html(status['content'], bot_handle=my_handle)
                    user_handle = get_full_handle(account)
                    
                    # Only reply to owners for now or if we decide to open it up
                    if not any(owner == user_handle or user_handle.startswith(owner) for owner in owners):
                        continue

                    logger.info(f"Processing snac2 mention from {user_handle}")

                    history = []
                    try:
                        if me:
                            context = mastodon.get_status_context(status['id'])
                            for ancestor in context['ancestors'][-3:]: # Less history for snac2 simplicity
                                role = "assistant" if ancestor['account']['id'] == me['id'] else "user"
                                history.append({"role": role, "content": clean_snac_html(ancestor['content'], bot_handle=my_handle)})
                    except: pass

                    prompt = f"Your name is Cuboid. You're on a minimalist snac2 server. User {user_handle} said: {clean_content}."
                    
                    ai_response = ai.decide_action(prompt, is_conversational=True, history=history).strip()
                    if "AI Error" in ai_response: continue

                    final_reply = f"{user_handle} {ai_response}"
                    try:
                        mastodon.reply_to_status(status['id'], final_reply, visibility=visibility)
                        logger.info(f"Replied to {user_handle} on snac2.")
                    except Exception as e:
                        logger.error(f"Failed to reply on snac2: {e}")

            await asyncio.sleep(60) # Slightly slower polling for snac2
        except Exception as e:
            logger.error(f"Snac2 Loop Error: {e}")
            await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(main())
