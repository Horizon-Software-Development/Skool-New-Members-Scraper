import time
import random
import requests
import json
import psycopg2
import logging
import os

from authentication import login, get_all_cookies, fetch_members_page, get_build_id
from browser import browser_init
from config import DB, SKOOL, LOGGING, APP

# Setup logging
os.makedirs(LOGGING.LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGGING.get_log_file_path("member_scraper")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# --- DB HELPERS ---
def get_conn():
    """Get database connection using config."""
    return psycopg2.connect(**DB.get_connection_params())

def member_exists(cur, member_id):
    cur.execute("SELECT 1 FROM public.email_list WHERE id = %s", (member_id,))
    return cur.fetchone() is not None

def insert_member(cur, m):
    cur.execute(
        """
        INSERT INTO public.email_list
          (id, username, first_name, last_name, joined_at,
           location, bio, facebook, instagram, linkedin, twitter,
           website, youtube, email, phone, revenue, has_paid)
        VALUES (%s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, NULL)
        ON CONFLICT (id) DO NOTHING;
        """,
        (
            m["id"],
            m["username"],
            m["firstName"],
            m["lastName"],
            m["joinedAt"],
            m.get("location"),
            m.get("bio"),
            m.get("facebook"),
            m.get("instagram"),
            m.get("linkedin"),
            m.get("twitter"),
            m.get("website"),
            m.get("youtube"),
            m.get("What is your email? "),
            m.get("What is your phone number? "),
            m.get("What’s your current revenue? "),
        ),
    )
    print(f"Inserted member {m['username']} ({m['id']})", flush=True)

# --- SCRAPER ---
def extract_members(data):
    users = data["pageProps"]["users"]
    results = []
    print(f"Extracting {len(users)} members from page data", flush=True)

    for u in users:
        meta = u.get("metadata", {})
        member_meta = u.get("member", {}).get("metadata", {})
        survey_answers = {}

        survey_raw = member_meta.get("survey")
        if survey_raw:
            try:
                survey_data = json.loads(survey_raw)
                for qa in survey_data.get("survey", []):
                    survey_answers[qa["question"]] = qa["answer"]
            except Exception:
                pass

        results.append({
            "id": u.get("id"),
            "username": u.get("name"),
            "firstName": u.get("firstName"),
            "lastName": u.get("lastName"),
            "joinedAt": u.get("createdAt"),
            "location": meta.get("location", ""),
            "bio": meta.get("bio", ""),
            "facebook": meta.get("linkFacebook", ""),
            "instagram": meta.get("linkInstagram", ""),
            "linkedin": meta.get("linkLinkedin", ""),
            "twitter": meta.get("linkTwitter", ""),
            "website": meta.get("linkWebsite", ""),
            "youtube": meta.get("linkYoutube", ""),
            **survey_answers
        })
    return results


def get_last_processed_page():
    """Get the last successfully processed page from a checkpoint file"""
    checkpoint_file = os.path.join(LOGGING.LOG_DIR, "last_page_checkpoint.txt")
    try:
        if os.path.exists(checkpoint_file):
            with open(checkpoint_file, 'r') as f:
                return int(f.read().strip())
    except Exception as e:
        logger.warning(f"Could not read checkpoint file: {e}")
    return 1

def save_checkpoint(page):
    """Save the current page to checkpoint file"""
    checkpoint_file = os.path.join(LOGGING.LOG_DIR, "last_page_checkpoint.txt")
    try:
        with open(checkpoint_file, 'w') as f:
            f.write(str(page))
    except Exception as e:
        logger.warning(f"Could not save checkpoint: {e}")

def clear_checkpoint():
    """Clear the checkpoint file when job completes successfully"""
    checkpoint_file = os.path.join(LOGGING.LOG_DIR, "last_page_checkpoint.txt")
    try:
        if os.path.exists(checkpoint_file):
            os.remove(checkpoint_file)
            logger.info("🗑️ Checkpoint file cleared")
    except Exception as e:
        logger.warning(f"Could not clear checkpoint: {e}")

def fetch_and_store_members(session, build_id):
    # Check for checkpoint to resume from
    start_page = get_last_processed_page()
    if start_page > 1:
        logger.info(f"🔄 Resuming from checkpoint: page {start_page}")
        print(f"🔄 Resuming from checkpoint: page {start_page}", flush=True)

    page = start_page
    inserted_count = 0
    consecutive_errors = 0
    max_retries = APP.MAX_PAGE_RETRIES

    with get_conn() as conn:
        with conn.cursor() as cur:
            while True:
                retry_count = 0
                page_success = False

                # Retry logic for each page
                while retry_count < max_retries and not page_success:
                    try:
                        logger.info(f"Fetching page {page} (attempt {retry_count + 1}/{max_retries})")
                        print(f"📄 Fetching page {page} (attempt {retry_count + 1}/{max_retries})", flush=True)

                        data = fetch_members_page(session, build_id, page=page)
                        page_success = True
                        consecutive_errors = 0  # Reset consecutive error counter on success

                    except Exception as e:
                        retry_count += 1
                        consecutive_errors += 1
                        logger.error(f"❌ Failed on page {page}, attempt {retry_count}: {e}")
                        print(f"❌ Failed on page {page}, attempt {retry_count}: {e}", flush=True)

                        if retry_count < max_retries:
                            wait_time = min(10 * retry_count, 60)  # Exponential backoff, max 1 minute
                            logger.info(f"⏳ Waiting {wait_time}s before retry...")
                            print(f"⏳ Waiting {wait_time}s before retry...", flush=True)
                            time.sleep(wait_time)

                        # If too many consecutive errors across pages, stop
                        if consecutive_errors >= APP.MAX_CONSECUTIVE_ERRORS:
                            logger.error("❌ Too many consecutive errors across pages, stopping")
                            print("❌ Too many consecutive errors across pages, stopping", flush=True)
                            return inserted_count

                # If we couldn't fetch the page after all retries, skip it
                if not page_success:
                    logger.error(f"❌ Failed to fetch page {page} after {max_retries} attempts, skipping")
                    print(f"❌ Failed to fetch page {page} after {max_retries} attempts, skipping", flush=True)
                    page += 1
                    continue

                try:
                    members = extract_members(data)
                    if not members:
                        logger.info(f"No members found on page {page}, stopping.")
                        print(f"No members found on page {page}, stopping.", flush=True)
                        break

                    page_inserted = 0
                    for m in members:
                        try:
                            if member_exists(cur, m["id"]):
                                logger.info(f"⚠️ Member {m['username']} already exists. Stopping import.")
                                print(f"⚠️ Member {m['username']} already exists. Stopping import.", flush=True)
                                return inserted_count
                            insert_member(cur, m)
                            inserted_count += 1
                            page_inserted += 1

                            # Log progress every 10 members
                            if page_inserted % 10 == 0:
                                logger.info(f"✓ Inserted {page_inserted} members from page {page} so far...")
                                print(f"✓ Inserted {page_inserted} members from page {page} so far...", flush=True)

                        except psycopg2.Error as db_e:
                            logger.error(f"Database error inserting member {m.get('username', 'unknown')}: {db_e}")
                            print(f"❌ Database error inserting {m.get('username', 'unknown')}: {db_e}", flush=True)
                            # For database errors, we might want to reconnect
                            try:
                                conn.rollback()
                            except:
                                pass
                        except Exception as e:
                            logger.error(f"Error inserting member {m.get('username', 'unknown')}: {e}")
                            print(f"❌ Error inserting {m.get('username', 'unknown')}: {e}", flush=True)

                    total_pages = data["pageProps"].get("totalPages", page)
                    logger.info(f"✅ Page {page}/{total_pages} completed. Inserted {page_inserted} new members (Total: {inserted_count})")
                    print(f"✅ Page {page}/{total_pages} completed. Inserted {page_inserted} new members (Total: {inserted_count})", flush=True)

                    if page >= total_pages:
                        logger.info("Reached last page.")
                        print("Reached last page.", flush=True)
                        break

                    # Commit after each page and save checkpoint
                    try:
                        conn.commit()
                        save_checkpoint(page)
                        logger.info(f"💾 Changes committed after page {page}, checkpoint saved")
                    except Exception as commit_e:
                        logger.error(f"❌ Error committing after page {page}: {commit_e}")
                        print(f"❌ Error committing after page {page}: {commit_e}", flush=True)

                except Exception as e:
                    logger.error(f"❌ Error processing page {page}: {e}")
                    print(f"❌ Error processing page {page}: {e}", flush=True)
                    consecutive_errors += 1

                    # Try to rollback on error
                    try:
                        conn.rollback()
                    except:
                        pass

                # Adaptive delay based on success/failure
                if page_success:
                    delay = random.uniform(APP.MIN_DELAY_BETWEEN_PAGES, APP.MAX_DELAY_BETWEEN_PAGES)
                else:
                    delay = random.uniform(APP.MAX_DELAY_BETWEEN_PAGES, APP.MAX_DELAY_BETWEEN_PAGES * 2)

                logger.info(f"⏳ Waiting {delay:.1f}s before next page...")
                time.sleep(delay)
                page += 1

    return inserted_count


if __name__ == "__main__":
    driver = None
    try:
        logger.info("Starting member_scraper script")
        print("Starting member_scraper script", flush=True)

        driver = browser_init()
        logger.info("Browser initialized")
        print("Browser initialized successfully", flush=True)
        
        login(driver)
        logger.info("Login completed")
        
        build_id = get_build_id(driver)
        logger.info(f"Got build_id: {build_id}")

        session = requests.Session()
        session.cookies.update(get_all_cookies(driver))

        print(f"Got build_id: {build_id}", flush=True)

        inserted_count = fetch_and_store_members(session, build_id)

        clear_checkpoint()  # Clear checkpoint on successful completion
        logger.info(f"🎉 Finished import. Inserted {inserted_count} new members.")
        print(f"🎉 Finished import. Inserted {inserted_count} new members.", flush=True)

    except Exception as e:
        logger.error(f"Critical error in member_scraper script: {e}")
        print(f"Critical error: {e}", flush=True)
        raise
    finally:
        if driver:
            try:
                driver.quit()
                logger.info("Browser closed")
            except Exception as e:
                logger.error(f"Error closing browser: {e}")
