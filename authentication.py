import re
import requests
import time
import sys
from selenium.webdriver.common.by import By
from browser import save_cookies, random_sleep
from config import SKOOL

def get_build_id(driver):
    """
    Extracts the build ID from the members page.
    """
    print("Extracting build_id from members page...", flush=True)
    # Load members page and extract build_id from <script> tags
    driver.get(SKOOL.get_members_url())
    time.sleep(5)  # give scripts time to load

    scripts = driver.find_elements(By.CSS_SELECTOR, "script[src*='/_next/static/']")
    for s in scripts:
        src = s.get_attribute("src")
        match = re.search(r"/_next/static/([^/]+)/_buildManifest\.js", src)
        if match:
            build_id = match.group(1)
            print("Found build_id:", build_id, flush=True)
            return build_id

    raise RuntimeError("Could not extract build ID from script tags after login")
def login(driver):
    """
    Logs in to the Skool website and returns the build_id.
    """
    login_url = "https://www.skool.com/login"
    driver.get(login_url)
    random_sleep()
    print("At login page", flush=True)
    if len(driver.find_elements(By.ID, "email")) == 0:
        print("already logged in", flush=True)
    else:
        print("Logging in...", flush=True)
        email_input = driver.find_element(By.ID, "email")
        email_input.clear()
        email_input.send_keys(SKOOL.EMAIL)

        password_input = driver.find_element(By.ID, "password")
        password_input.clear()
        password_input.send_keys(SKOOL.PASSWORD)

        log_in = driver.find_element(By.XPATH, "//button[normalize-space()='Log In']")
        log_in.click()
        random_sleep()
        print("logged in", flush=True)

    save_cookies(driver)


def get_all_cookies(driver):
    """
    Extracts ALL cookies from Selenium and returns them as a dict.
    """
    print("Extracting cookies from browser...", flush=True)
    cookies = driver.get_cookies()
    return {c["name"]: c["value"] for c in cookies}


def fetch_members_page(session, build_id, page=1):
    """
    Fetches one page of members JSON using the dynamic build ID.
    Uses a persistent requests.Session with full cookies.
    """
    url = f"{SKOOL.BASE_URL}/_next/data/{build_id}/{SKOOL.GROUP_NAME}/-/members.json"

    params = {
        "t": "active",
        "p": page,
        "online": "",
        "levels": "",
        "price": "",
        "courseIds": "",
        "sortType": "",
        "monthly": "false",
        "annual": "false",
        "trials": "false",
        "group": SKOOL.GROUP_NAME,
    }
    headers = {
        "x-nextjs-data": "1",
        "Referer": SKOOL.get_members_url(),
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36 OPR/121.0.0.0",
        "sec-ch-ua": '"Opera GX";v="121", "Chromium";v="137", "Not/A)Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    resp = session.get(url, params=params, headers=headers)
    print(f"Fetched members page {page}, status {resp.status_code}", flush=True)
    if resp.status_code != 200:
        print("Response:", resp.text[:300], flush=True)
        resp.raise_for_status()
    return resp.json()
