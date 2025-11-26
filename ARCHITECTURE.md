# Architecture Documentation

This document explains how the Skool Scraper works, its components, and where to make customizations.

## Overview

The Skool Scraper is a Python application that:
1. **Scrapes new members** from a Skool community and stores them in a PostgreSQL database
2. **Checks payment status** for existing members by analyzing their group memberships
3. **Sends notifications** to Discord webhooks about job status and results

The application runs in a Docker container with Selenium Grid for browser automation.

## Project Structure

```
skool-scraper/
├── main.py                 # Main orchestrator - runs both scraping scripts
├── member_scraper.py       # Scrapes new members from Skool
├── payment_checker.py      # Checks payment status for existing members
├── authentication.py        # Handles Skool login and session management
├── browser.py              # Selenium WebDriver initialization and management
├── config.py               # Centralized configuration management
├── .env.example            # Environment variable template
├── requirements.txt        # Python dependencies
├── Dockerfile              # Container build instructions
├── docker-compose.yml      # Multi-container orchestration
├── DATABASE.md             # Database schema documentation
├── ARCHITECTURE.md         # This file - system architecture
└── README.md               # Setup and usage instructions
```

## Component Details

### 1. Configuration (`config.py`)

**Purpose**: Centralizes all configuration values from environment variables.

**Key Classes**:
- `DatabaseConfig`: Database connection settings
- `SkoolConfig`: Skool authentication and community settings
- `DiscordConfig`: Discord webhook URLs
- `SeleniumConfig`: Browser automation settings
- `LoggingConfig`: Log file paths and levels
- `AppConfig`: Application-wide settings (timeouts, retries, delays)

**Usage**:
```python
from config import DB, SKOOL, DISCORD, SELENIUM, LOGGING, APP

# Database connection
conn = psycopg2.connect(**DB.get_connection_params())

# Skool credentials
email = SKOOL.EMAIL
password = SKOOL.PASSWORD

# Discord webhooks
webhook_urls = DISCORD.get_webhook_urls()
```

**Customization**: All settings come from `.env` file. See `.env.example` for available options.

### 2. Main Orchestrator (`main.py`)

**Purpose**: Coordinates the execution of both scraping scripts and sends notifications.

**Flow**:
1. Waits for Selenium Grid to be ready
2. Runs `member_scraper.py` to get new members
3. Waits 30 seconds
4. Runs `payment_checker.py` to check payment status
5. Sends Discord notifications with results

**Key Functions**:
- `send_discord_notification()`: Sends completion notifications to main webhooks
- `send_detailed_notification()`: Sends detailed logs to detailed webhook
- `run_script()`: Executes a Python script and captures output

**Customization**:
- **Change script execution order**: Modify the `main()` function
- **Add more scripts**: Add additional `run_script()` calls
- **Modify delays**: Change `time.sleep()` values or use `APP` config constants

### 3. Member Scraper (`member_scraper.py`)

**Purpose**: Scrapes new members from Skool community and inserts them into the database.

**Flow**:
1. Initializes browser and logs into Skool
2. Extracts build ID from the members page
3. Creates a requests session with browser cookies
4. Fetches members page by page via API
5. Extracts member data and inserts into database
6. Stops when it encounters an existing member (all new members processed)
7. Uses checkpoint system to resume from last page on failure

**Key Functions**:
- `get_conn()`: Creates database connection
- `member_exists()`: Checks if member already exists in database
- `insert_member()`: Inserts new member into database
- `extract_members()`: Parses API response to extract member data
- `fetch_and_store_members()`: Main scraping loop

**Database Operations**:
- **Insert**: `INSERT INTO public.email_list ... ON CONFLICT (id) DO NOTHING`
- **Check existence**: `SELECT 1 FROM public.email_list WHERE id = %s`

**Customization**:
- **Change table name**: Update SQL queries (lines 40, 46, 208)
- **Add new fields**: Modify `insert_member()` and `extract_members()` functions
- **Change scraping logic**: Modify `fetch_and_store_members()` function
- **Adjust retry logic**: Modify `APP.MAX_PAGE_RETRIES` in `config.py`
- **Change rate limiting**: Modify `APP.MIN_DELAY_BETWEEN_PAGES` and `APP.MAX_DELAY_BETWEEN_PAGES`

### 4. Payment Checker (`payment_checker.py`)

**Purpose**: Checks if existing members have paid group memberships.

**Flow**:
1. Connects to database
2. Gets list of members where `has_paid IS NULL`
3. For each member:
   - Fetches their profile page
   - Parses `__NEXT_DATA__` to get group memberships
   - Checks if any group has a paid membership (currentABp > 0)
   - Updates `has_paid` field in database
4. Commits changes in batches

**Key Functions**:
- `get_target_list()`: Gets members to check from database
- `fetch_user_groups()`: Fetches user's groups from profile page
- `check_paid()`: Determines if user has paid memberships
- `update_member_paid_status()`: Updates database with payment status

**Database Operations**:
- **Get targets**: `SELECT id, username FROM public.email_list WHERE has_paid IS NULL`
- **Update status**: `UPDATE public.email_list SET has_paid = %s WHERE id = %s`

**Customization**:
- **Change table name**: Update SQL queries (lines 37, 117)
- **Modify payment detection logic**: Change `check_paid()` function
- **Adjust batch size**: Modify `APP.PAYMENT_CHECK_BATCH_SIZE` in `config.py`
- **Change rate limiting**: Modify `APP.MIN_DELAY_BETWEEN_MEMBERS` and `APP.MAX_DELAY_BETWEEN_MEMBERS`

### 5. Authentication (`authentication.py`)

**Purpose**: Handles Skool login and provides session management.

**Key Functions**:
- `login()`: Logs into Skool using credentials from config
- `get_build_id()`: Extracts Next.js build ID from members page
- `get_all_cookies()`: Extracts all cookies from browser session
- `fetch_members_page()`: Fetches a page of members via API

**Customization**:
- **Change login flow**: Modify `login()` function
- **Modify API endpoints**: Update URLs in `fetch_members_page()` to use `SKOOL` config
- **Add 2FA support**: Extend `login()` function

### 6. Browser Management (`browser.py`)

**Purpose**: Manages Selenium WebDriver initialization and cookie persistence.

**Key Functions**:
- `browser_init()`: Initializes Chrome browser (local or remote via Selenium Grid)
- `save_cookies()`: Saves browser cookies to file
- `load_cookies()`: Loads saved cookies into browser
- `wait_for_grid()`: Waits for Selenium Grid to be ready

**Customization**:
- **Change browser options**: Modify `browser_init()` function
- **Use different browser**: Change WebDriver initialization
- **Modify cookie storage**: Change paths in `save_cookies()` and `load_cookies()`

## Database Integration

### Where Database Calls Are Made

1. **Member Scraper** (`member_scraper.py`):
   - Line 30-37: `get_conn()` - Creates connection
   - Line 39-41: `member_exists()` - Checks if member exists
   - Line 43-74: `insert_member()` - Inserts new member
   - Line 157: Opens database connection context
   - Line 208: Checks member existence
   - Line 212: Inserts member
   - Line 244: Commits transaction

2. **Payment Checker** (`payment_checker.py`):
   - Line 126-132: Creates database connection
   - Line 36-40: `get_target_list()` - Gets members to check
   - Line 116-120: `update_member_paid_status()` - Updates payment status
   - Line 160: Commits batch updates
   - Line 179: Final commit

### Switching Database Providers

To switch from PostgreSQL to another database:

1. **Update `config.py`**:
   - Modify `DatabaseConfig` class to use different connection parameters
   - Update `get_connection_params()` method

2. **Update database driver**:
   - Change `psycopg2` import to your database driver (e.g., `pymysql` for MySQL)
   - Update `requirements.txt` with new driver

3. **Update SQL syntax**:
   - PostgreSQL uses `%s` for parameters
   - MySQL uses `%s` as well
   - SQLite uses `?`
   - Adjust parameter placeholders in all SQL queries

4. **Update connection calls**:
   - Modify `get_conn()` in `member_scraper.py`
   - Modify connection in `payment_checker.py`

### Example: Switching to MySQL

```python
# In config.py
import pymysql

class DatabaseConfig:
    # ... same structure ...
    
    @classmethod
    def get_connection_params(cls) -> dict:
        return {
            "host": cls.HOST,
            "port": int(cls.PORT),
            "database": cls.NAME,  # MySQL uses 'database' not 'dbname'
            "user": cls.USER,
            "password": cls.PASSWORD,
        }

# In member_scraper.py and payment_checker.py
import pymysql
conn = pymysql.connect(**DB.get_connection_params())
```

## Webhook Integration

### Where Webhook Calls Are Made

1. **Main Orchestrator** (`main.py`):
   - Line 32-57: `send_discord_notification()` - Sends completion notifications
   - Line 59-83: `send_detailed_notification()` - Sends detailed logs
   - Line 173: Sends start notification
   - Line 139: Sends error notifications
   - Line 148: Sends timeout notifications
   - Line 156: Sends exception notifications
   - Line 220: Sends success notification
   - Line 230: Sends failure notification
   - Line 243: Sends critical error notification

### Switching to Other Notification Services

To replace Discord webhooks with another service (Slack, email, etc.):

1. **Create new notification module** (`notifications.py`):
```python
import requests
from config import NOTIFICATION_CONFIG

def send_notification(message, is_error=False):
    """Send notification to your service"""
    payload = {
        "message": message,
        "level": "error" if is_error else "info"
    }
    requests.post(NOTIFICATION_CONFIG.WEBHOOK_URL, json=payload)
```

2. **Update `config.py`**:
```python
class NotificationConfig:
    WEBHOOK_URL = os.getenv("NOTIFICATION_WEBHOOK_URL", "")
    # Add other service-specific config
```

3. **Replace Discord calls in `main.py`**:
```python
# Old
send_discord_notification(message, is_error)

# New
from notifications import send_notification
send_notification(message, is_error)
```

### Example: Switching to Slack

```python
# In config.py
class SlackConfig:
    WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
    
# In main.py or new notifications.py
def send_slack_notification(message, is_error=False):
    payload = {
        "text": message,
        "username": "Skool Scraper",
        "icon_emoji": ":robot_face:"
    }
    if is_error:
        payload["color"] = "danger"
    else:
        payload["color"] = "good"
    
    requests.post(SlackConfig.WEBHOOK_URL, json=payload)
```

### Example: Switching to Email

```python
# In config.py
class EmailConfig:
    SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    EMAIL_FROM = os.getenv("EMAIL_FROM", "")
    EMAIL_TO = os.getenv("EMAIL_TO", "")
    EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")

# In notifications.py
import smtplib
from email.mime.text import MIMEText
from config import EmailConfig

def send_email_notification(message, is_error=False):
    msg = MIMEText(message)
    msg['Subject'] = f"Skool Scraper {'Error' if is_error else 'Success'}"
    msg['From'] = EmailConfig.EMAIL_FROM
    msg['To'] = EmailConfig.EMAIL_TO
    
    with smtplib.SMTP(EmailConfig.SMTP_SERVER, EmailConfig.SMTP_PORT) as server:
        server.starttls()
        server.login(EmailConfig.EMAIL_FROM, EmailConfig.EMAIL_PASSWORD)
        server.send_message(msg)
```

## Data Flow

### Member Scraping Flow

```
main.py
  └─> member_scraper.py
       ├─> browser.py (initialize browser)
       ├─> authentication.py (login to Skool)
       ├─> authentication.py (get build ID)
       ├─> authentication.py (fetch members page 1)
       ├─> extract_members() (parse JSON)
       ├─> insert_member() (save to database)
       ├─> authentication.py (fetch members page 2)
       ├─> ... (repeat for all pages)
       └─> clear_checkpoint() (on success)
```

### Payment Checking Flow

```
main.py
  └─> payment_checker.py
       ├─> get_target_list() (get members with has_paid=NULL)
       ├─> For each member:
       │    ├─> fetch_user_groups() (get profile page)
       │    ├─> check_paid() (analyze groups)
       │    └─> update_member_paid_status() (update database)
       └─> commit() (save changes)
```

## Error Handling

### Checkpoint System

The member scraper uses a checkpoint system to resume from the last successfully processed page:

- **Checkpoint file**: `logs/last_page_checkpoint.txt`
- **Saved after**: Each page is successfully committed
- **Cleared on**: Successful completion of all pages
- **Resumed from**: Last saved page number on restart

### Retry Logic

- **Page retries**: Up to 3 attempts per page (configurable via `APP.MAX_PAGE_RETRIES`)
- **Consecutive errors**: Stops after 10 consecutive errors (configurable via `APP.MAX_CONSECUTIVE_ERRORS`)
- **Exponential backoff**: Wait time increases with each retry (2s, 4s, 8s)

### Error Notifications

- **Script failures**: Sent to detailed webhook
- **Timeouts**: Sent to detailed webhook
- **Critical errors**: Sent to both main and detailed webhooks
- **Job completion**: Summary sent to main webhooks

## Configuration Management

All configuration is centralized in `config.py` and loaded from environment variables in `.env`:

- **Database**: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- **Skool**: `SKOOL_EMAIL`, `SKOOL_PASSWORD`, `SKOOL_GROUP_NAME`
- **Discord**: `DISCORD_WEBHOOK_URLS`, `DISCORD_DETAILED_WEBHOOK_URL`
- **Selenium**: `USE_SELENIUM_GRID`, `SELENIUM_HUB_URL`, `USER_DATA_DIR`
- **Logging**: `LOG_DIR`, `LOG_LEVEL`

See `.env.example` for all available options.

## Performance Considerations

- **Rate limiting**: Built-in delays between requests to avoid being blocked
- **Batch commits**: Payment checker commits in batches of 10 (configurable)
- **Checkpoint system**: Allows resuming long-running scrapes
- **Connection pooling**: Database connections are created per script run
- **Cookie persistence**: Saves and reuses browser cookies to avoid re-login

## Security Considerations

- **Credentials**: Stored in `.env` file (never commit to git)
- **Database**: Uses parameterized queries to prevent SQL injection
- **Cookies**: Stored locally in `data/cookies.pkl`
- **Webhooks**: URLs should be kept secret (use environment variables)

## Extending the System

### Adding New Data Fields

1. Update database schema (see `DATABASE.md`)
2. Modify `extract_members()` in `member_scraper.py` to extract new field
3. Update `insert_member()` SQL query to include new field
4. Update `DATABASE.md` documentation

### Adding New Scraping Scripts

1. Create new script (e.g., `activity_scraper.py`)
2. Add to `main.py`:
```python
success, output = run_script("activity_scraper.py", "Scrape Activity")
results.append({
    "script": "Scrape Activity",
    "success": success,
    "output": output
})
```

### Adding New Notification Channels

1. Create notification function in `main.py` or separate module
2. Add configuration to `config.py`
3. Replace or supplement Discord calls with new notification function

## Troubleshooting

### Common Issues

1. **Database connection fails**: Check `.env` credentials and network connectivity
2. **Selenium Grid not ready**: Increase `APP.SELENIUM_GRID_WAIT_TIME` in `config.py`
3. **Login fails**: Verify Skool credentials and check for 2FA/CAPTCHA
4. **Webhook not sending**: Check webhook URL and network connectivity
5. **Checkpoint file issues**: Delete `logs/last_page_checkpoint.txt` to start fresh

### Debug Mode

Enable verbose logging by setting in `.env`:
```
LOG_LEVEL=DEBUG
```

## Further Reading

- `DATABASE.md`: Database schema and operations
- `README.md`: Setup and deployment instructions
- `.env.example`: Available configuration options

