# Database Schema Documentation

This document describes the database structure used by the Skool Scraper.

## Table: `public.email_list`

The main table that stores member information scraped from Skool communities.

### Schema

```sql
CREATE TABLE public.email_list (
    id VARCHAR PRIMARY KEY,                    -- Skool member ID (unique identifier)
    username VARCHAR,                          -- Skool username
    first_name VARCHAR,                        -- Member's first name
    last_name VARCHAR,                         -- Member's last name
    joined_at TIMESTAMP,                       -- When the member joined the community
    location VARCHAR,                          -- Member's location (from profile)
    bio TEXT,                                  -- Member's bio/description
    facebook VARCHAR,                          -- Facebook profile URL
    instagram VARCHAR,                         -- Instagram profile URL
    linkedin VARCHAR,                          -- LinkedIn profile URL
    twitter VARCHAR,                           -- Twitter/X profile URL
    website VARCHAR,                           -- Personal website URL
    youtube VARCHAR,                           -- YouTube channel URL
    email VARCHAR,                             -- Email address (from survey, if provided)
    phone VARCHAR,                             -- Phone number (from survey, if provided)
    revenue VARCHAR,                           -- Revenue information (from survey, if provided)
    has_paid BOOLEAN                           -- Payment status (NULL = not checked, TRUE = paid, FALSE = free)
);
```

### Field Descriptions

- **id**: The unique Skool member ID. Used as the primary key and for conflict detection.
- **username**: The Skool username (e.g., "john-doe")
- **first_name**: Member's first name from their profile
- **last_name**: Member's last name from their profile
- **joined_at**: Timestamp when the member joined the Skool community
- **location**: Geographic location from member's profile
- **bio**: Member's bio or description text
- **facebook, instagram, linkedin, twitter, website, youtube**: Social media and website links from profile
- **email**: Email address collected from survey responses (field name: "What is your email? ")
- **phone**: Phone number collected from survey responses (field name: "What is your phone number? ")
- **revenue**: Revenue information collected from survey responses (field name: "What's your current revenue? ")
- **has_paid**: Payment status:
  - `NULL`: Payment status has not been checked yet
  - `TRUE`: Member has at least one paid group membership
  - `FALSE`: Member has no paid group memberships

### Indexes

The primary key on `id` automatically creates an index for fast lookups.

### Data Flow

1. **Member Scraping** (`member_scraper.py`):
   - Inserts new members with `has_paid = NULL`
   - Uses `ON CONFLICT (id) DO NOTHING` to prevent duplicates
   - Stops when it encounters an existing member (indicates all new members have been processed)

2. **Payment Status Checking** (`payment_checker.py`):
   - Queries members where `has_paid IS NULL`
   - Checks each member's groups for paid memberships
   - Updates `has_paid` to `TRUE` or `FALSE`

### Database Operations

#### Inserting Members

Located in: `member_scraper.py` → `insert_member()`

```python
INSERT INTO public.email_list
  (id, username, first_name, last_name, joined_at,
   location, bio, facebook, instagram, linkedin, twitter,
   website, youtube, email, phone, revenue, has_paid)
VALUES (%s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, NULL)
ON CONFLICT (id) DO NOTHING;
```

#### Checking Member Existence

Located in: `member_scraper.py` → `member_exists()`

```python
SELECT 1 FROM public.email_list WHERE id = %s
```

#### Getting Members to Check Payment Status

Located in: `payment_checker.py` → `get_target_list()`

```python
SELECT id, username
FROM public.email_list
WHERE has_paid IS NULL;
```

#### Updating Payment Status

Located in: `payment_checker.py` → `update_member_paid_status()`

```python
UPDATE public.email_list
SET has_paid = %s
WHERE id = %s;
```

### Customization

To modify database operations:

1. **Change table name**: Update all SQL queries in:
   - `member_scraper.py` (lines 40, 46, 208)
   - `payment_checker.py` (lines 37, 117)

2. **Add new fields**: 
   - Update the INSERT statement in `member_scraper.py` → `insert_member()`
   - Update the data extraction in `member_scraper.py` → `extract_members()`
   - Update this documentation

3. **Change database provider**:
   - Modify `config.py` → `DatabaseConfig` class
   - Update connection logic in `member_scraper.py` and `payment_checker.py`
   - Adjust SQL syntax if switching from PostgreSQL to another database

### Connection Configuration

Database connection settings are managed in `config.py`:

```python
from config import DB

conn = psycopg2.connect(**DB.get_connection_params())
```

Environment variables:
- `DB_HOST`: Database hostname
- `DB_PORT`: Database port (default: 5432)
- `DB_NAME`: Database name
- `DB_USER`: Database username
- `DB_PASSWORD`: Database password

