# Skool Scraper - Docker Deployment

A containerized Skool community member scraper that runs daily to collect new members and check payment status, with Discord notifications.

## Features

- **Automated member scraping** from Skool communities
- **Payment status checking** for existing members
- **Docker containerized** with Selenium Grid
- **Discord notifications** for job status and errors
- **Comprehensive error handling** and logging
- **Daily scheduling** via Ubuntu cron

## Prerequisites

- Ubuntu server (tested on 20.04+)
- Docker and Docker Compose installed
- Vultr server or similar VPS

## Quick Start

### 1. Clone and Setup

```bash
git clone <your-repo> skool-scraper
cd skool-scraper

# Create necessary directories
mkdir -p data logs
chmod 755 data logs
```

### 2. Environment Configuration

Copy `.env.example` to `.env` and fill in your actual values:

```bash
cp .env.example .env
# Edit .env with your credentials
```

Required environment variables:
- Database credentials (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`)
- Skool credentials (`SKOOL_EMAIL`, `SKOOL_PASSWORD`)
- Discord webhooks (optional): `DISCORD_WEBHOOK_URLS`, `DISCORD_DETAILED_WEBHOOK_URL`


### 3. Build and Deploy

```bash
# Build and start services
docker-compose up -d

# Check logs
docker-compose logs -f skool-scraper
```

### 4. Setup Daily Cron Job

```bash
# Edit crontab
crontab -e

# Add this line to run daily at 9 AM UTC
0 9 * * * cd /path/to/skool-scraper && docker-compose run --rm skool-scraper python main.py >> /var/log/skool-scraper-cron.log 2>&1
```

## Architecture

### Services

1. **skool-scraper**: Main Python application (waits for Selenium health check)
2. **selenium**: Chrome browser automation service (v4.25.0 with health checks)

### Scripts

- **main.py**: Orchestrates both scraping scripts with Discord notifications
- **member_scraper.py**: Scrapes new community members and stores them in database
- **payment_checker.py**: Checks payment status for existing members
- **authentication.py**: Handles Skool login and session management
- **browser.py**: Selenium WebDriver initialization and management
- **config.py**: Centralized configuration management (loads from `.env`)

### Configuration

All configuration is managed through `config.py` which loads from environment variables in `.env`. See `.env.example` for all available options.

Key configuration classes:
- `DatabaseConfig`: Database connection settings
- `SkoolConfig`: Skool authentication and community settings
- `DiscordConfig`: Discord webhook URLs
- `SeleniumConfig`: Browser automation settings
- `AppConfig`: Application-wide settings (timeouts, retries, delays)

## Discord Notifications

The application sends notifications to Discord webhooks for:
- ✅ Job start/completion
- ❌ Script failures and errors
- 📊 Progress updates and summaries

Webhooks are configured via environment variables in `.env`:
- `DISCORD_WEBHOOK_URLS`: Comma-separated list of webhook URLs for completion notifications
- `DISCORD_DETAILED_WEBHOOK_URL`: Single webhook URL for detailed logs and errors

If Discord webhooks are not configured, notifications are simply logged.

## Monitoring and Logs

### View Logs
```bash
# Real-time logs
docker-compose logs -f

# Specific service logs
docker-compose logs skool-scraper
docker-compose logs selenium

# Log files (mounted volumes)
tail -f logs/main.log
tail -f logs/member_scraper.log  
tail -f logs/payment_checker.log
```

### Health Checks
```bash
# Check service status
docker-compose ps

# Test individual scripts
docker-compose exec skool-scraper python member_scraper.py
docker-compose exec skool-scraper python payment_checker.py
```

## Troubleshooting

### Common Issues

**Selenium Connection Failed**
```bash
# Check selenium service
docker-compose logs selenium
# Restart if needed
docker-compose restart selenium
```

**Database Connection Issues**
```bash
# Verify credentials in .env file
# Test connection
docker-compose exec skool-scraper python -c "
import psycopg2
from config import DB
conn = psycopg2.connect(**DB.get_connection_params())
print('Database connected successfully')
"
```

**Login Issues**
- Verify Skool credentials in `.env`
- Check for 2FA or CAPTCHA requirements
- Review browser logs for authentication errors

### Manual Testing

```bash
# Run single script
docker-compose run --rm skool-scraper python member_scraper.py
docker-compose run --rm skool-scraper python payment_checker.py

# Run main orchestrator
docker-compose run --rm skool-scraper python main.py

# Interactive debugging
docker-compose exec skool-scraper bash
```

## Documentation

- **[ARCHITECTURE.md](ARCHITECTURE.md)**: Detailed system architecture, component descriptions, and customization guides
- **[DATABASE.md](DATABASE.md)**: Database schema documentation and operations
- **[.env.example](.env.example)**: Environment variable template with all available options

## Security Considerations

- Store sensitive credentials in `.env` file (not in git - already in `.gitignore`)
- Use strong database passwords
- Regularly update Docker images
- Monitor logs for suspicious activity
- Consider rate limiting to avoid being blocked
- Never commit `.env`, `data/`, `logs/`, or `venv/` directories

## Scaling and Performance

- **Memory**: Allocate at least 2GB RAM for Chrome instances
- **Storage**: Automatic log rotation configured (daily for app logs, weekly for cron)
- **Network**: Ensure stable internet connection for scraping
- **Database**: Monitor connection pool usage
- **Reliability**: Selenium health checks ensure browser readiness before scraping

## Backup Strategy

```bash
# Backup data directory
tar -czf skool-scraper-backup-$(date +%Y%m%d).tar.gz data/ logs/ .env

# Database backups should be handled by your database provider (Supabase)
```

## Production Deployment Checklist

- [ ] Server has adequate resources (2GB+ RAM, 20GB+ storage)
- [ ] Docker and Docker Compose installed
- [ ] Environment variables configured
- [ ] Cron job scheduled
- [ ] Discord webhooks tested
- [ ] Log rotation configured
- [ ] Monitoring alerts set up
- [ ] Backup strategy implemented

## Customization

### Changing Database Operations

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for detailed instructions on:
- Where database calls are made
- How to switch database providers
- How to modify database operations

### Changing Webhook/Notification Services

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for detailed instructions on:
- Where webhook calls are made
- How to switch to Slack, email, or other services
- How to customize notification formats

### Configuration

All settings can be customized via environment variables in `.env`. See `.env.example` for available options and `config.py` for how they're used.

## Support

For issues and questions:
1. Check the logs first
2. Review Discord notifications for error details
3. Test individual components
4. Check database connectivity
5. Review [ARCHITECTURE.md](ARCHITECTURE.md) for customization help

## License

This project is for legitimate data collection purposes only. Ensure compliance with Skool's Terms of Service and applicable data protection laws.
