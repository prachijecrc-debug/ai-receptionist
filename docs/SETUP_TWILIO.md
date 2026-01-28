# Twilio Setup Guide

This guide walks you through setting up Twilio for phone call handling.

## Overview

Twilio connects phone calls to your AI Receptionist via:
1. **Phone Number** - The number callers dial
2. **Webhook** - Notifies your server of incoming calls
3. **Media Streams** - Real-time audio via WebSocket

---

## Step 1: Create Twilio Account

1. Go to [twilio.com](https://www.twilio.com)
2. Click **Sign Up**
3. Verify your email and phone number
4. Complete the onboarding wizard

### Trial Account Limitations:
- Can only call verified numbers
- Calls include "trial account" message
- Limited credits (~$15)

To remove limitations, upgrade to a paid account and add funds.

---

## Step 2: Buy a Phone Number

1. In the Twilio Console, go to **Phone Numbers** → **Manage** → **Buy a Number**
2. Select your country
3. Check **Voice** capability
4. Click **Search**
5. Choose a number and click **Buy**

**Cost:** ~$1.00/month (US numbers)

---

## Step 3: Get Your Credentials

### Account SID and Auth Token

1. Go to **Account** → **API keys & tokens**
2. Or find them on the Console Dashboard

```
Account SID: ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
Auth Token:  xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

### Add to .env:
```ini
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+1234567890
```

---

## Step 4: Set Up Local Tunnel (Development)

Twilio needs to reach your local server. Use ngrok:

### Install ngrok:
```bash
# macOS
brew install ngrok

# Or download from https://ngrok.com/download
```

### Create ngrok account (free):
1. Sign up at [ngrok.com](https://ngrok.com)
2. Get your auth token
3. Configure: `ngrok config add-authtoken YOUR_TOKEN`

### Start tunnel:
```bash
ngrok http 5000
```

You'll see output like:
```
Forwarding    https://abc123.ngrok-free.app -> http://localhost:5000
```

Copy the `https://...ngrok-free.app` URL.

---

## Step 5: Configure Webhook

1. Go to **Phone Numbers** → **Manage** → **Active Numbers**
2. Click your phone number
3. Scroll to **Voice Configuration**
4. Set:
   - **A Call Comes In:** Webhook
   - **URL:** `https://your-ngrok-url.ngrok-free.app/incoming-call`
   - **HTTP Method:** POST
5. Click **Save**

![Twilio Webhook Config](https://www.twilio.com/docs/static/img/voice-webhook-config.png)

---

## Step 6: Start Your Server

```bash
# Terminal 1: Start the server
uvicorn app.main:app --port 5000 --reload

# Terminal 2: Keep ngrok running
ngrok http 5000
```

---

## Step 7: Test the Call

1. Call your Twilio phone number from your cell phone
2. You should hear the greeting
3. Watch the server logs for activity:

```
INFO - Incoming call - connecting to wss://abc123.ngrok-free.app/media-stream
INFO - WebSocket connection accepted
INFO - Stream started: MZxxxxxxxx
INFO - User said: Hello, I'd like to book an appointment
INFO - Agent response: Sure! When would you like to come in?
```

---

## Webhook URL Patterns

| Environment | URL Pattern |
|-------------|-------------|
| Local (ngrok) | `https://xyz.ngrok-free.app/incoming-call` |
| Render | `https://your-app.onrender.com/incoming-call` |
| Railway | `https://your-app.up.railway.app/incoming-call` |
| AWS | `https://your-domain.com/incoming-call` |

---

## TwiML Response

When a call comes in, your server returns TwiML (Twilio Markup Language):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>Hi, thanks for calling!</Say>
    <Connect>
        <Stream url="wss://your-server/media-stream" />
    </Connect>
</Response>
```

- `<Say>` - Initial greeting (before WebSocket connects)
- `<Connect><Stream>` - Opens bidirectional WebSocket

---

## Media Stream Events

Your WebSocket receives these events from Twilio:

### `connected`
WebSocket connection established.

### `start`
Stream started. Contains `streamSid`.
```json
{
  "event": "start",
  "start": {
    "streamSid": "MZxxxxx",
    "callSid": "CAxxxxx"
  }
}
```

### `media`
Audio data from caller.
```json
{
  "event": "media",
  "media": {
    "payload": "base64_encoded_mulaw_audio"
  }
}
```

### `stop`
Call ended.

---

## Sending Audio Back

To play audio to the caller, send:
```json
{
  "event": "media",
  "streamSid": "MZxxxxx",
  "media": {
    "payload": "base64_encoded_mulaw_audio"
  }
}
```

To stop current audio (barge-in):
```json
{
  "event": "clear",
  "streamSid": "MZxxxxx"
}
```

---

## Troubleshooting

### "ngrok tunnel not found"
- Ensure ngrok is running
- Copy the https URL (not http)
- Update Twilio webhook if URL changed

### "Call goes to voicemail"
- Check webhook URL is correct
- Verify server is running
- Check Twilio error logs in console

### "No audio heard"
- Verify TTS is working (test with CLI)
- Check audio format is mulaw 8kHz
- Look for WebSocket errors in logs

### "Webhook returns error"
- Check server logs for exceptions
- Verify `/incoming-call` endpoint works
- Test: `curl -X POST https://your-url/incoming-call`

### View Twilio Logs
1. Go to **Monitor** → **Logs** → **Calls**
2. Click on a call to see details
3. Check **Error Code** and **Warning Code**

---

## Production Considerations

### 1. Use a Stable URL
In production, use a real domain instead of ngrok:
- Deploy to Render, Railway, or AWS
- Use a custom domain with HTTPS

### 2. Webhook Validation
Verify requests are from Twilio:
```python
from twilio.request_validator import RequestValidator

validator = RequestValidator(TWILIO_AUTH_TOKEN)
is_valid = validator.validate(url, params, signature)
```

### 3. Handle Errors Gracefully
Return fallback TwiML if your server fails:
```xml
<Response>
    <Say>We're experiencing technical difficulties. Please call back later.</Say>
    <Hangup />
</Response>
```

### 4. Monitor Costs
- Set up billing alerts in Twilio
- Monitor call duration
- Review monthly invoices
