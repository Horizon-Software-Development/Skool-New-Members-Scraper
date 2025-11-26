import psycopg2
from colorama import Fore, init
import requests
import time
import random
import json
import logging
import os
from bs4 import BeautifulSoup
from config import DB, SKOOL, LOGGING, APP

# Setup logging
os.makedirs(LOGGING.LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGGING.get_log_file_path("payment_checker")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# enable colors
init(autoreset=True)


def get_target_list(cur):
    """
    Returns list of members where has_paid is NULL.
    Each item is a dict {id, username}.
    """
    cur.execute("""
        SELECT id, username
        FROM public.email_list
        WHERE has_paid IS NULL;
    """)
    rows = cur.fetchall()
    members = [{"id": r[0], "username": r[1]} for r in rows]

    print(Fore.CYAN + f"🎯 Found {len(members)} members with has_paid=NULL", flush=True)
    return members


def fetch_user_groups(username, session, max_retries=3):
    """
    Fetch all groups a user belongs to by parsing __NEXT_DATA__ from their profile page.
    Retries on 502/5xx up to max_retries.
    """
    url = SKOOL.get_profile_url(username)
    for attempt in range(1, max_retries + 1):
        try:
            resp = session.get(url, timeout=15)
            if resp.status_code >= 500:
                raise requests.HTTPError(f"Server error {resp.status_code}")
            resp.raise_for_status()
            break
        except requests.RequestException as e:
            if attempt < max_retries:
                wait = 2 ** attempt  # exponential backoff (2s, 4s, 8s)
                print(Fore.YELLOW + f"⚠️  {username}: attempt {attempt} failed ({e}), retrying in {wait}s...", flush=True)
                time.sleep(wait)
                continue
            else:
                raise RuntimeError(f"Failed to fetch {username} after {max_retries} retries: {e}")

    soup = BeautifulSoup(resp.text, "html.parser")
    script_tag = soup.find("script", {"id": "__NEXT_DATA__"})
    if not script_tag:
        raise RuntimeError(f"Could not find __NEXT_DATA__ for {username}")

    data = json.loads(script_tag.string)
    groups = (
        data.get("props", {})
            .get("pageProps", {})
            .get("currentUser", {})
            .get("profileData", {})
            .get("groupsMemberOf", [])
    )
    return groups


def check_paid(username, session):
    """
    Checks if a member has at least one paid group.
    """
    try:
        groups = fetch_user_groups(username, session)
    except Exception as e:
        print(Fore.RED + f"❌ Failed to fetch groups for {username}: {e}", flush=True)
        return None  # skip this one, don’t mark

    if not groups:
        print(Fore.YELLOW + f"⚠️  {username} has no groups", flush=True)
        return False  # no groups means not paid
    for g in groups:
        meta = g.get("metadata", {})
        current_abp = meta.get("currentABp")
        if current_abp:
            try:
                parsed = json.loads(current_abp)
                if int(parsed.get("amount", 0)) > 0:
                    return True
            except Exception:
                continue
    return False


def update_member_paid_status(cur, member_id, has_paid):
    """
    Updates the has_paid status for a member in the database.
    """
    cur.execute("""
        UPDATE public.email_list
        SET has_paid = %s
        WHERE id = %s;
    """, (has_paid, member_id))


if __name__ == "__main__":
    try:
        logger.info("Starting payment_checker script")
        conn = psycopg2.connect(**DB.get_connection_params())
        cur = conn.cursor()
        logger.info("Database connection established")

        target = get_target_list(cur)
        logger.info(f"Found {len(target)} members to process")

        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/137.0.0.0 Safari/537.36"
        })

        batch_size = APP.PAYMENT_CHECK_BATCH_SIZE
        processed = 0
        errors = 0

        for i, m in enumerate(target):
            try:
                has_paid = check_paid(m["username"], session)
                if has_paid is not None:
                    update_member_paid_status(cur, m["id"], has_paid)
                    processed += 1
                    logger.info(f"✓ {m['username']} → has_paid={has_paid}")
                    print(Fore.GREEN + f"✓ {m['username']} → has_paid={has_paid}", flush=True)

                    if processed % batch_size == 0:
                        conn.commit()
                        logger.info(f"💾 Committed {processed} updates")
                        print(Fore.YELLOW + f"💾 Committed {processed} updates", flush=True)
                else:
                    errors += 1
                    logger.warning(f"Skipped {m['username']} due to error")

                # Progress update
                if (i + 1) % 50 == 0:
                    logger.info(f"Progress: {i + 1}/{len(target)} members processed")

            except Exception as e:
                errors += 1
                logger.error(f"Error processing member {m.get('username', 'unknown')}: {e}")
                
            # sleep to avoid hammering Skool
            time.sleep(random.uniform(APP.MIN_DELAY_BETWEEN_MEMBERS, APP.MAX_DELAY_BETWEEN_MEMBERS))

        # commit leftovers
        conn.commit()
        logger.info(f"🎉 Script completed. Updated {processed} members, {errors} errors.")
        print(Fore.MAGENTA + f"🎉 Done. Updated {processed} members, {errors} errors.", flush=True)

        cur.close()
        conn.close()
        logger.info("Database connection closed")
        print("Closed DB and session", flush=True)

    except Exception as e:
        logger.error(f"Critical error in payment_checker script: {e}")
        print(Fore.RED + f"Critical error: {e}", flush=True)
        raise
