# API Setup Guide

This guide walks you through setting up all the required API keys for the AI Receptionist.

## Required APIs

| Service | Purpose | Free Tier | Pricing |
|---------|---------|-----------|---------|
| **Groq** | LLM (Llama-3) | Yes | Free for development |
| **Deepgram** | Speech-to-Text | $200 credit | Pay per minute |
| **Cartesia** | Text-to-Speech | Limited | Pay per character |
| **Google Cloud** | Calendar API | Yes | Free |
| **Twilio** | Phone Calls | Trial credit | ~$0.015/min |

---

## 1. Groq API Key

Groq provides ultra-fast LLM inference using their custom LPU hardware.

### Steps:

1. Go to [console.groq.com](https://console.groq.com)
2. Sign up or log in
3. Navigate to **API Keys**
4. Click **Create API Key**
5. Copy the key (starts with `gsk_`)

### Add to .env:
```
GROQ_API_KEY=gsk_your_key_here
```

### Test:
```bash
curl -X POST "https://api.groq.com/openai/v1/chat/completions" \
  -H "Authorization: Bearer $GROQ_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "llama3-8b-8192", "messages": [{"role": "user", "content": "Hello"}]}'
```

---

## 2. Deepgram API Key

Deepgram provides fast, accurate speech-to-text.

### Steps:

1. Go to [console.deepgram.com](https://console.deepgram.com)
2. Sign up (you get $200 free credit)
3. Navigate to **API Keys** in the sidebar
4. Click **Create Key**
5. Give it a name and select permissions
6. Copy the key

### Add to .env:
```
DEEPGRAM_API_KEY=your_deepgram_key_here
```

### Test:
```bash
curl -X POST "https://api.deepgram.com/v1/listen?model=nova-2" \
  -H "Authorization: Token $DEEPGRAM_API_KEY" \
  -H "Content-Type: audio/wav" \
  --data-binary @test_audio.wav
```

### Recommended Settings:
- **Model:** `nova-2` (best accuracy/speed balance)
- **Features:** punctuate, interim_results, endpointing

---

## 3. Cartesia API Key

Cartesia provides low-latency text-to-speech with natural voices.

### Steps:

1. Go to [cartesia.ai](https://cartesia.ai)
2. Sign up for an account
3. Navigate to your dashboard
4. Find or create an API key
5. Copy the key

### Add to .env:
```
CARTESIA_API_KEY=your_cartesia_key_here
```

### Browse Voices:
Visit [play.cartesia.ai](https://play.cartesia.ai) to preview voices and get voice IDs.

### Test:
```bash
curl -X POST "https://api.cartesia.ai/tts/bytes" \
  -H "X-API-Key: $CARTESIA_API_KEY" \
  -H "Cartesia-Version: 2024-06-10" \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "sonic-english",
    "transcript": "Hello, this is a test.",
    "voice": {"mode": "id", "id": "79a125e8-cd45-4c13-8a67-188112f4dd22"},
    "output_format": {"container": "raw", "encoding": "pcm_f32le", "sample_rate": 24000}
  }' --output test.raw
```

### Recommended Voice IDs:
- Female (professional): `79a125e8-cd45-4c13-8a67-188112f4dd22`
- Male (professional): Check play.cartesia.ai for options

---

## 4. Google Cloud (Calendar API)

See [SETUP_GOOGLE_CALENDAR.md](SETUP_GOOGLE_CALENDAR.md) for detailed instructions.

Quick summary:
1. Create GCP project
2. Enable Calendar API
3. Create service account
4. Download JSON key
5. Share calendar with service account email

### Add to .env:
```
GOOGLE_CALENDAR_ID=primary
GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json
```

---

## 5. Twilio

See [SETUP_TWILIO.md](SETUP_TWILIO.md) for detailed instructions.

Quick summary:
1. Create Twilio account
2. Buy a phone number (~$1/month)
3. Configure webhook URL
4. Note Account SID and Auth Token

### Add to .env:
```
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_PHONE_NUMBER=+1234567890
```

---

## Complete .env Example

```ini
# LLM
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Speech-to-Text
DEEPGRAM_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# Text-to-Speech
CARTESIA_API_KEY=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx

# Google Calendar (optional)
GOOGLE_CALENDAR_ID=primary
GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json

# Twilio (required for phone calls)
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+1234567890

# Server
PORT=5000
LOG_LEVEL=INFO
```

---

## Verify Setup

Run the CLI test to verify your API keys:

```bash
# Install dependencies
pip install -r requirements.txt

# Copy and configure .env
cp .env.example .env
# Edit .env with your keys

# Test (requires at least GROQ_API_KEY)
python test_cli.py
```

If everything is configured correctly, you'll see:
```
✅ Services initialized

🤖 Sarah: Hi, thanks for calling Bothell Family Dentistry! How can I help you?

👤 You: _
```

---

## Troubleshooting

### "GROQ_API_KEY not set"
- Ensure `.env` file exists in project root
- Check key doesn't have extra spaces
- Verify key starts with `gsk_`

### "Deepgram connection failed"
- Check API key is valid
- Ensure you have credit remaining
- Try the curl test above

### "TTS not working"
- Verify Cartesia API key
- Check voice ID exists
- Test with curl command above

### "Calendar not configured"
- Verify `service_account.json` exists
- Ensure calendar is shared with service account
- Check GOOGLE_CALENDAR_ID is correct
