from selenium import webdriver
from selenium.webdriver.chrome.options import Options
import pickle
import time
import random
import os
import logging
import requests
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from config import SELENIUM, LOGGING

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def save_cookies(driver):
    """Saves cookies to a file."""
    try:
        data_dir = os.path.dirname(SELENIUM.USER_DATA_DIR)
        os.makedirs(data_dir, exist_ok=True)
        cookie_path = os.path.join(data_dir, "cookies.pkl")
        pickle.dump(driver.get_cookies(), open(cookie_path, "wb"))
        logger.info("Cookies saved successfully")
    except Exception as e:
        logger.error(f"Failed to save cookies: {e}")

def load_cookies(driver):
    """Loads cookies from a file."""
    try:
        data_dir = os.path.dirname(SELENIUM.USER_DATA_DIR)
        cookie_path = os.path.join(data_dir, "cookies.pkl")
        cookies = pickle.load(open(cookie_path, "rb"))
        for cookie in cookies:
            driver.add_cookie(cookie)
        logger.info("Cookies loaded successfully")
    except FileNotFoundError:
        logger.info("No cookies file found, starting fresh")
    except Exception as e:
        logger.error(f"Failed to load cookies: {e}")

def wait_for_grid(hub_url, max_wait=120):
    """Wait for Selenium Grid to be ready"""
    start_time = time.time()
    while time.time() - start_time < max_wait:
        try:
            grid_status_url = hub_url.replace('/wd/hub', '') + '/status'
            response = requests.get(grid_status_url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data.get('value', {}).get('ready', False):
                    logger.info("Selenium Grid is ready")
                    return True
        except Exception as e:
            logger.warning(f"Grid not ready yet: {e}")

        logger.info("Waiting for Selenium Grid to be ready...")
        time.sleep(5)

    raise RuntimeError(f"Selenium Grid not ready after {max_wait} seconds")

def browser_init(headless=True, use_remote=None):
    """Initializes the Chrome browser with specified options."""
    if use_remote is None:
        use_remote = SELENIUM.USE_SELENIUM_GRID

    chrome_options = Options()
    chrome_options.add_argument("user-agent=" + SELENIUM.USER_AGENT)
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    
    if headless:
        chrome_options.add_argument("--headless=new")

    chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            if use_remote:
                logger.info(f"Connecting to Selenium Grid at {SELENIUM.SELENIUM_HUB_URL}")
                # Wait for Grid to be ready
                wait_for_grid(SELENIUM.SELENIUM_HUB_URL)

                driver = webdriver.Remote(
                    command_executor=SELENIUM.SELENIUM_HUB_URL,
                    options=chrome_options
                )
            else:
                logger.info("Using local ChromeDriver")
                os.makedirs(SELENIUM.USER_DATA_DIR, exist_ok=True)
                chrome_options.add_argument("--user-data-dir=" + SELENIUM.USER_DATA_DIR)
                service = Service(ChromeDriverManager().install())
                driver = webdriver.Chrome(service=service, options=chrome_options)
            
            driver.get("https://www.google.com/")
            load_cookies(driver)
            logger.info("Browser initialized successfully")
            return driver
            
        except Exception as e:
            logger.error(f"Browser initialization attempt {attempt + 1} failed: {e}")
            if attempt == max_retries - 1:
                raise RuntimeError(f"Failed to initialize browser after {max_retries} attempts: {e}")
            time.sleep(5)

def random_sleep():
    """
    Sleeps for a random duration between 1 and 4 seconds.
    """
    time.sleep(random.randint(1, 4))
