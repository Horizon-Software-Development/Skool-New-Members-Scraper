# GitHub Actions Deployment Setup

This guide will help you set up automated deployment to your Vultr server using GitHub Actions.

## Prerequisites

1. **Vultr Ubuntu Server** - Running Ubuntu 20.04+ 
2. **GitHub Repository** - Your code pushed to GitHub
3. **SSH Access** - To your server with key-based authentication

## Setup Steps

### 1. Generate SSH Key for Deployment

On your local machine or a secure environment:

```bash
# Generate SSH key pair
ssh-keygen -t rsa -b 4096 -C "github-actions-deploy" -f ~/.ssh/github_deploy_key

# Copy public key to your server
ssh-copy-id -i ~/.ssh/github_deploy_key.pub your-username@your-server-ip

# Test connection
ssh -i ~/.ssh/github_deploy_key your-username@your-server-ip
```

### 2. Configure GitHub Repository Secrets

Go to your GitHub repository → Settings → Secrets and Variables → Actions

Add these **Repository Secrets**:

#### Server Connection
```
SSH_PRIVATE_KEY     # Content of ~/.ssh/github_deploy_key (private key)
SSH_USER           # Your server username (e.g., ubuntu, root)
SERVER_HOST        # Your server IP address
```

#### Database Configuration
```
DB_HOST            # aws-0-us-east-2.pooler.supabase.com
DB_PORT            # 6543
DB_NAME            # postgres  
DB_USER            # postgres.joyjwhsvlngitwngfwnk
DB_PASSWORD        # 18@FGn3Ay1@3$
```

#### Skool Credentials
```
SKOOL_EMAIL        # nomadgrunts@gmail.com
SKOOL_PASSWORD     # Sanop3#5%
```

### 3. Server Preparation

SSH into your server and prepare it:

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Create deployment user (optional, for better security)
sudo useradd -m -s /bin/bash deploy
sudo usermod -aG sudo deploy
sudo usermod -aG docker deploy  # Will be added when Docker is installed

# Create deployment directory
sudo mkdir -p /opt/skool-scraper
sudo chown $USER:$USER /opt/skool-scraper

# Ensure SSH directory exists
mkdir -p ~/.ssh
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
```

### 4. Test Deployment

#### Manual Deployment Trigger

1. Go to your GitHub repository
2. Click **Actions** tab
3. Select **Deploy to Server** workflow
4. Click **Run workflow**
5. Choose environment and click **Run workflow**

#### Automatic Deployment

Push code to `main` or `master` branch:

```bash
git add .
git commit -m "Deploy skool scraper"
git push origin main
```

## Deployment Process

The GitHub Actions workflow will:

1. ✅ **Connect** to your server via SSH
2. ✅ **Deploy** latest code using rsync
3. ✅ **Install** Docker & Docker Compose (if needed)
4. ✅ **Create** environment file with secrets
5. ✅ **Build** and start Docker containers
6. ✅ **Setup** daily cron job (9 AM UTC)
7. ✅ **Test** database connection
8. ✅ **Notify** Discord channels of success/failure

## Monitoring Deployment

### GitHub Actions Logs
- Go to repository → Actions tab
- Click on latest workflow run
- View detailed logs for each step

### Server Monitoring
```bash
# SSH to server
ssh your-username@your-server-ip

# Check containers
cd /opt/skool-scraper
docker-compose ps
docker-compose logs -f

# Check cron job
crontab -l
tail -f /var/log/skool-scraper-cron.log

# Manual test run
docker-compose run --rm skool-scraper python main.py
```

### Discord Notifications
- Deployment success/failure notifications sent automatically
- Job execution results sent daily after cron runs

## Troubleshooting

### Common Issues

**SSH Connection Failed**
```bash
# Test SSH key locally
ssh -i ~/.ssh/github_deploy_key your-username@your-server-ip

# Check GitHub secret format - should be the ENTIRE private key:
-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAFwAAAAdzc2gtcn...
-----END OPENSSH PRIVATE KEY-----
```

**Permission Denied**
```bash
# On server, fix permissions
sudo chown -R $USER:$USER /opt/skool-scraper
chmod 755 /opt/skool-scraper
```

**Docker Issues**
```bash
# Restart Docker service
sudo systemctl restart docker
sudo systemctl enable docker

# Add user to docker group
sudo usermod -aG docker $USER
# Then logout and login again
```

**Database Connection Failed**
- Verify all DB_* secrets in GitHub match your Supabase credentials
- Test connection manually from server

## Security Best Practices

1. **Use separate deployment user** instead of root
2. **Restrict SSH key** to specific IP (GitHub Actions IPs)
3. **Regular key rotation** - generate new SSH keys periodically
4. **Monitor logs** for suspicious deployment activity
5. **Use environment-specific secrets** for staging vs production

## Manual Rollback

If deployment fails and you need to rollback:

```bash
# SSH to server
ssh your-username@your-server-ip
cd /opt/skool-scraper

# Stop current containers
docker-compose down

# Pull previous working version
git checkout <previous-commit-hash>

# Rebuild and restart
docker-compose build --no-cache
docker-compose up -d
```

## Environment Variables

You can customize the deployment by modifying these in the workflow:

- **Cron Schedule**: Currently set to `0 9 * * *` (9 AM UTC daily)
- **Deployment Path**: `/opt/skool-scraper` 
- **Log Path**: `/var/log/skool-scraper-cron.log`

## Support

If you encounter issues:

1. **Check GitHub Actions logs** first
2. **SSH to server** and check Docker logs
3. **Review Discord notifications** for error details
4. **Test individual components** manually

The deployment system provides comprehensive logging and notifications to help diagnose any issues quickly.