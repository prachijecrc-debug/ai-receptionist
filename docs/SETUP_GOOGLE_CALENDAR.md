# Google Calendar Setup Guide

This guide walks you through setting up Google Calendar integration for appointment booking.

## Overview

The AI Receptionist uses a **Service Account** to access Google Calendar. This allows the bot to:
- Check availability (free/busy query)
- Create appointments
- No user login required

---

## Step 1: Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Click the project dropdown (top left)
3. Click **New Project**
4. Enter a name (e.g., "AI Receptionist")
5. Click **Create**

---

## Step 2: Enable Calendar API

1. In your project, go to **APIs & Services** → **Library**
2. Search for "Google Calendar API"
3. Click on it
4. Click **Enable**

---

## Step 3: Create Service Account

1. Go to **APIs & Services** → **Credentials**
2. Click **Create Credentials** → **Service Account**
3. Fill in:
   - **Service account name:** `ai-receptionist`
   - **Service account ID:** (auto-generated)
4. Click **Create and Continue**
5. Skip the optional steps (click **Done**)

---

## Step 4: Download JSON Key

1. In **Credentials**, find your service account
2. Click on the service account email
3. Go to **Keys** tab
4. Click **Add Key** → **Create new key**
5. Select **JSON**
6. Click **Create**

The JSON file downloads automatically. 

**Important:** 
- Rename it to `service_account.json`
- Place it in your project root directory
- **Never commit this file to git!**

---

## Step 5: Share Calendar with Service Account

This is the critical step! The service account needs permission to access your calendar.

1. Open the downloaded JSON file
2. Find the `client_email` field (looks like `ai-receptionist@project-id.iam.gserviceaccount.com`)
3. Copy this email address
4. Open [Google Calendar](https://calendar.google.com)
5. Find the calendar you want to use (usually your main calendar)
6. Click the three dots → **Settings and sharing**
7. Scroll to **Share with specific people or groups**
8. Click **Add people and groups**
9. Paste the service account email
10. Set permission to **Make changes to events**
11. Click **Send**

---

## Step 6: Get Calendar ID

For your primary calendar:
- The ID is usually your email address
- Or you can use `primary` as a shortcut

For a specific calendar:
1. In Calendar settings, scroll to **Integrate calendar**
2. Copy the **Calendar ID**

---

## Step 7: Configure Environment

Add to your `.env` file:

```ini
GOOGLE_CALENDAR_ID=primary
# Or use your email: GOOGLE_CALENDAR_ID=your-email@gmail.com
# Or use specific calendar ID: GOOGLE_CALENDAR_ID=abc123@group.calendar.google.com

GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json
```

---

## Step 8: Test the Integration

### Quick Test with Python:

```python
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/calendar']
SERVICE_ACCOUNT_FILE = 'service_account.json'
CALENDAR_ID = 'primary'  # or your calendar ID

credentials = service_account.Credentials.from_service_account_file(
    SERVICE_ACCOUNT_FILE, scopes=SCOPES)
service = build('calendar', 'v3', credentials=credentials)

# List upcoming events
events_result = service.events().list(
    calendarId=CALENDAR_ID,
    maxResults=10
).execute()

events = events_result.get('items', [])
for event in events:
    print(event.get('summary'))
```

### Test with CLI:

```bash
python test_cli.py

# Then try:
👤 You: Is tomorrow at 2pm available?
```

---

## Service Account JSON Structure

Your `service_account.json` should look like this:

```json
{
  "type": "service_account",
  "project_id": "your-project-id",
  "private_key_id": "...",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
  "client_email": "ai-receptionist@your-project.iam.gserviceaccount.com",
  "client_id": "123456789",
  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
  "token_uri": "https://oauth2.googleapis.com/token",
  "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
  "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/..."
}
```

---

## Troubleshooting

### "service_account.json not found"
- Ensure the file is in your project root
- Check the filename is exact (case-sensitive)
- Verify `GOOGLE_SERVICE_ACCOUNT_FILE` env var

### "Calendar not found" or "403 Forbidden"
- Verify you shared the calendar with the service account email
- Check the permission level is "Make changes to events"
- Confirm the Calendar ID is correct

### "API not enabled"
- Go to Google Cloud Console
- Enable the Google Calendar API
- Wait a few minutes for propagation

### "Invalid credentials"
- Re-download the JSON key file
- Ensure the key hasn't been deleted in Google Cloud

### Events not appearing
- Check timezone settings in config.yaml
- Verify the calendar ID matches where you're looking
- Service account events appear under the service account name

---

## Security Best Practices

### 1. Protect the JSON Key
```gitignore
# In .gitignore
service_account.json
```

### 2. Use Environment Variables in Production
Instead of a file, use the JSON content:
```python
import json
import os

credentials_info = json.loads(os.getenv('GOOGLE_CREDENTIALS_JSON'))
credentials = service_account.Credentials.from_service_account_info(
    credentials_info, scopes=SCOPES)
```

### 3. Limit Permissions
- Only share the specific calendar needed
- Don't use owner-level access
- Rotate keys periodically

### 4. Monitor Access
- Review Calendar audit logs
- Set up alerts for suspicious activity

---

## Using a Dedicated Calendar

For production, consider creating a dedicated calendar:

1. In Google Calendar, click **+** next to "Other calendars"
2. Click **Create new calendar**
3. Name it (e.g., "Appointments")
4. Share it with your service account
5. Use its Calendar ID in your config

Benefits:
- Keeps personal events separate
- Easier to manage permissions
- Clearer audit trail

---

## Timezone Handling

The system uses the timezone from `config.yaml`:

```yaml
business:
  timezone: "America/Los_Angeles"
```

Ensure this matches your business location to avoid scheduling errors.

Common timezones:
- `America/New_York` - Eastern
- `America/Chicago` - Central
- `America/Denver` - Mountain
- `America/Los_Angeles` - Pacific
- `Europe/London` - UK
- `Asia/Tokyo` - Japan
