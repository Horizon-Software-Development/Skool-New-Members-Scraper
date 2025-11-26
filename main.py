#!/usr/bin/env python3

import subprocess
import logging
import os
import requests
import json
import time
from datetime import datetime
from config import DISCORD, LOGGING, APP, SELENIUM

# Setup logging
os.makedirs(LOGGING.LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGGING.get_log_file_path("main")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def send_discord_notification(message, is_error=False):
    """Send notification to Discord webhooks (completion notifications only)"""
    if not DISCORD.is_enabled():
        logger.debug("Discord notifications disabled, skipping")
        return
    
    embed = {
        "title": "🤖 Skool Scraper",
        "description": message,
        "color": 0xff0000 if is_error else 0x00ff00,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "footer": {
            "text": "Skool Scraper Bot"
        }
    }

    payload = {"embeds": [embed]}

    webhook_urls = DISCORD.get_webhook_urls()
    for webhook_url in webhook_urls:
        try:
            response = requests.post(
                webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            response.raise_for_status()
            logger.info(f"Discord notification sent successfully to webhook")
        except Exception as e:
            logger.error(f"Failed to send Discord notification: {e}")

def send_detailed_notification(message, is_error=False):
    """Send detailed notification to detailed webhook only"""
    if not DISCORD.DETAILED_WEBHOOK_URL:
        logger.debug("Detailed Discord webhook not configured, skipping")
        return
    
    embed = {
        "title": "🤖 Skool Scraper - Detailed Log",
        "description": message,
        "color": 0xff0000 if is_error else 0x00ff00,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "footer": {
            "text": "Detailed Scraper Logs"
        }
    }

    payload = {"embeds": [embed]}

    try:
        response = requests.post(
            DISCORD.DETAILED_WEBHOOK_URL,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        response.raise_for_status()
        logger.info(f"Detailed notification sent successfully")
    except Exception as e:
        logger.error(f"Failed to send detailed notification: {e}")

def run_script(script_name, description):
    """Run a Python script and return success status with output"""
    logger.info(f"Starting {description}")
    
    try:
        result = subprocess.run(
            ["python", script_name],
            capture_output=True,
            text=True,
            timeout=APP.SCRIPT_TIMEOUT,
            env={**os.environ, 'PYTHONUNBUFFERED': '1'}  # Force unbuffered output
        )
        
        if result.returncode == 0:
            logger.info(f"{description} completed successfully")

            # Print all stdout from the script for debugging
            if result.stdout.strip():
                print("=== SCRIPT OUTPUT ===", flush=True)
                print(result.stdout, flush=True)
                print("=== END SCRIPT OUTPUT ===", flush=True)

            # Print any stderr (warnings, etc.)
            if result.stderr.strip():
                print("=== SCRIPT STDERR ===", flush=True)
                print(result.stderr, flush=True)
                print("=== END SCRIPT STDERR ===", flush=True)

            # Extract useful info from output
            output_lines = result.stdout.strip().split('\n')

            # Extract counts from output
            if "member_scraper" in script_name or "get_new_members" in script_name:
                # Look for "Inserted X new members" pattern
                for line in output_lines:
                    if "Inserted" in line and "new members" in line:
                        return True, line.strip()
            elif "payment_checker" in script_name or "get_paid" in script_name:
                # Look for "Updated X members" pattern
                for line in output_lines:
                    if "Updated" in line and "members" in line:
                        return True, line.strip()

            # Fallback to success lines
            success_lines = [line for line in output_lines if '✓' in line or 'Done' in line or 'Finished' in line]
            summary = '\n'.join(success_lines[-3:]) if success_lines else "Script completed successfully"
            return True, summary
        else:
            logger.error(f"{description} failed with return code {result.returncode}")
            logger.error(f"Error: {result.stderr}")
            error_msg = result.stderr.strip() if result.stderr.strip() else "Script failed with unknown error"

            # Send error to detailed webhook
            detailed_error = f"❌ **{description} Failed**\n\n```\n{error_msg}\n```\nReturn code: {result.returncode}"
            send_detailed_notification(detailed_error, is_error=True)

            return False, error_msg

    except subprocess.TimeoutExpired:
        error_msg = f"{description} timed out after {APP.SCRIPT_TIMEOUT} seconds"
        logger.error(error_msg)

        # Send timeout to detailed webhook
        send_detailed_notification(f"⏰ **{description} Timeout**\n\n{error_msg}", is_error=True)

        return False, error_msg
    except Exception as e:
        error_msg = f"Failed to run {description}: {str(e)}"
        logger.error(error_msg)

        # Send exception to detailed webhook
        send_detailed_notification(f"💥 **{description} Exception**\n\n```\n{error_msg}\n```", is_error=True)

        return False, error_msg

def main():
    """Main function to run both scripts with Discord notifications"""
    logger.info("=" * 60)
    logger.info("Starting Skool Scraper Job")
    logger.info("=" * 60)

    # Add startup delay to ensure Selenium Grid is fully ready
    if SELENIUM.USE_SELENIUM_GRID:
        logger.info("Waiting for Selenium Grid to be fully ready...")
        time.sleep(APP.SELENIUM_GRID_WAIT_TIME)

    # Send starting notification to detailed webhook only
    start_time = datetime.now()
    send_detailed_notification(f"🚀 **Starting Skool Scraper Job**\nTime: {start_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    results = []
    overall_success = True
    
    # Run member_scraper.py first (or get_new_members.py for backward compatibility)
    script_name = "member_scraper.py" if os.path.exists("member_scraper.py") else "get_new_members.py"
    success, output = run_script(script_name, "Get New Members")
    results.append({
        "script": "Get New Members",
        "success": success,
        "output": output
    })
    
    if not success:
        overall_success = False
    
    # Wait between scripts
    time.sleep(30)
    
    # Run payment_checker.py (or get_paid.py for backward compatibility)
    script_name = "payment_checker.py" if os.path.exists("payment_checker.py") else "get_paid.py"
    success, output = run_script(script_name, "Get Paid Status")
    results.append({
        "script": "Get Paid Status", 
        "success": success,
        "output": output
    })
    
    if not success:
        overall_success = False
    
    # Send completion notification
    end_time = datetime.now()
    duration = end_time - start_time
    
    # Create summary of both scripts with details
    summary_lines = []
    for result in results:
        status_icon = "✅" if result["success"] else "❌"
        if result["success"] and result["output"]:
            summary_lines.append(f"{status_icon} {result['script']}: {result['output']}")
        else:
            summary_lines.append(f"{status_icon} {result['script']}")

    summary = "\n".join(summary_lines)
    
    if overall_success:
        final_msg = f"🎉 **Daily Skool Scraper - Success**\n\n{summary}\n\nDuration: {duration}\nCompleted: {end_time.strftime('%Y-%m-%d %H:%M:%S UTC')}"
        send_discord_notification(final_msg)
    else:
        # Include error details for failures
        error_details = []
        for result in results:
            if not result["success"]:
                error_details.append(f"**{result['script']}**: {result['output'][:200]}...")
        
        error_summary = "\n".join(error_details)
        final_msg = f"⚠️ **Daily Skool Scraper - Failed**\n\n{summary}\n\n**Errors:**\n{error_summary}\n\nDuration: {duration}\nCompleted: {end_time.strftime('%Y-%m-%d %H:%M:%S UTC')}"
        send_discord_notification(final_msg, is_error=True)
    
    logger.info(f"Job completed in {duration}")
    logger.info("=" * 60)
    
    return overall_success

if __name__ == "__main__":
    try:
        success = main()
        exit(0 if success else 1)
    except Exception as e:
        logger.error(f"Critical error in main script: {e}")
        send_discord_notification(f"💥 **Critical Error**\n```{str(e)}```", is_error=True)
        exit(1)