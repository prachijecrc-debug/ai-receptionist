# Configuration Guide

This document explains all configuration options in `config.yaml`.

## Overview

The `config.yaml` file controls all aspects of the AI Receptionist's behavior. Copy and modify this file for each client deployment.

---

## Configuration Sections

### Business Information

```yaml
business:
  name: "Bothell Family Dentistry"
  type: "dental"
  timezone: "America/Los_Angeles"
  hours:
    monday: "08:00-17:00"
    tuesday: "08:00-17:00"
    wednesday: "08:00-17:00"
    thursday: "08:00-17:00"
    friday: "08:00-17:00"
    saturday: "closed"
    sunday: "closed"
```

| Field | Description | Example |
|-------|-------------|---------|
| `name` | Business name used in prompts | "Bothell Family Dentistry" |
| `type` | Business category | dental, medical, plumbing, legal, general |
| `timezone` | IANA timezone | "America/Los_Angeles" |
| `hours` | Operating hours per day | "08:00-17:00" or "closed" |

---

### Agent Personality

```yaml
agent:
  name: "Sarah"
  personality: "warm, professional, concise, helpful"
  greeting: "Hi, thanks for calling Bothell Family Dentistry! This is Sarah, how can I help you today?"
  style:
    max_sentences: 2
    tone: "friendly"
    use_fillers: true
```

| Field | Description | Options |
|-------|-------------|---------|
| `name` | Agent's name | Any name |
| `personality` | Traits for system prompt | Comma-separated traits |
| `greeting` | First message when call connects | Any text |
| `style.max_sentences` | Max sentences per response | 1-3 recommended |
| `style.tone` | Communication style | professional, casual, friendly |
| `style.use_fillers` | Use "um", "let me check" | true/false |

---

### Voice Configuration

```yaml
voice:
  provider: "cartesia"
  voice_id: "79a125e8-cd45-4c13-8a67-188112f4dd22"
  speed: 1.0
  emotion: "friendly"
```

| Field | Description | Options |
|-------|-------------|---------|
| `provider` | TTS provider | "cartesia" (only option currently) |
| `voice_id` | Cartesia voice identifier | See [play.cartesia.ai](https://play.cartesia.ai) |
| `speed` | Speech rate | 0.5 (slow) - 1.5 (fast) |
| `emotion` | Voice emotion/style | Depends on voice capability |

### Popular Voice IDs:

| Voice | ID | Description |
|-------|-----|-------------|
| Female (US) | `79a125e8-cd45-4c13-8a67-188112f4dd22` | Professional, warm |
| Male (US) | Browse at play.cartesia.ai | Various options |

---

### LLM Configuration

```yaml
llm:
  model: "llama3-8b-8192"
  temperature: 0.7
  max_tokens: 150
```

| Field | Description | Options |
|-------|-------------|---------|
| `model` | Groq model name | llama3-8b-8192, llama3-70b-8192, mixtral-8x7b-32768 |
| `temperature` | Response creativity | 0.0 (deterministic) - 1.0 (creative) |
| `max_tokens` | Max response length | 50-500 (150 recommended for voice) |

### Model Comparison:

| Model | Speed | Quality | Best For |
|-------|-------|---------|----------|
| llama3-8b-8192 | Fastest | Good | Most use cases |
| llama3-70b-8192 | Slower | Best | Complex conversations |
| mixtral-8x7b-32768 | Fast | Good | Long context |

---

### Speech-to-Text Configuration

```yaml
stt:
  model: "nova-2"
  language: "en-US"
  punctuate: true
  endpointing: 300
  interim_results: true
```

| Field | Description | Options |
|-------|-------------|---------|
| `model` | Deepgram model | nova-2 (recommended), nova, enhanced |
| `language` | Language code | en-US, en-GB, es, fr, etc. |
| `punctuate` | Add punctuation | true/false |
| `endpointing` | Silence detection (ms) | 200-500 (300 recommended) |
| `interim_results` | Return partial results | true (for lower latency) |

---

### Tools Configuration

#### Calendar Tool

```yaml
tools:
  calendar:
    enabled: true
    slot_duration: 30
    max_advance_days: 90
    buffer_minutes: 0
```

| Field | Description | Options |
|-------|-------------|---------|
| `enabled` | Enable calendar features | true/false |
| `slot_duration` | Appointment length (minutes) | 15, 30, 60 |
| `max_advance_days` | How far ahead to book | 30, 60, 90 |
| `buffer_minutes` | Gap between appointments | 0, 5, 10, 15 |

#### FAQ Tool

```yaml
tools:
  faq:
    enabled: true
    entries:
      - question: "What are your hours?"
        answer: "We're open Monday through Friday, 8 AM to 5 PM."
      - question: "Do you accept insurance?"
        answer: "Yes, we accept most major dental insurance plans."
```

Add frequently asked questions here. The agent will use these to answer common queries without needing to search.

---

### Call Handling

```yaml
call_handling:
  max_duration: 600
  silence_timeout: 30
  transfer_number: null
  voicemail_enabled: false
```

| Field | Description | Options |
|-------|-------------|---------|
| `max_duration` | Max call length (seconds) | 0 = unlimited |
| `silence_timeout` | Hang up after silence (seconds) | 20-60 |
| `transfer_number` | Number to transfer to | Phone number or null |
| `voicemail_enabled` | Enable voicemail | true/false |

---

### Barge-In Configuration

```yaml
barge_in:
  enabled: true
  min_speech_duration: 200
  energy_threshold: 0.1
```

| Field | Description | Options |
|-------|-------------|---------|
| `enabled` | Allow interruptions | true/false |
| `min_speech_duration` | Minimum speech to trigger (ms) | 100-300 |
| `energy_threshold` | Audio energy threshold | 0.05-0.2 |

---

## Example Configurations

### Dental Office

```yaml
business:
  name: "Smile Dental Care"
  type: "dental"
  timezone: "America/New_York"

agent:
  name: "Emma"
  personality: "warm, caring, professional"
  greeting: "Thank you for calling Smile Dental Care! This is Emma, how may I assist you?"

tools:
  calendar:
    enabled: true
    slot_duration: 30
  faq:
    entries:
      - question: "Do you do emergency appointments?"
        answer: "Yes, we reserve slots for dental emergencies. Let me check availability."
```

### Plumbing Service

```yaml
business:
  name: "Quick Fix Plumbing"
  type: "plumbing"
  timezone: "America/Chicago"

agent:
  name: "Mike"
  personality: "friendly, efficient, helpful"
  greeting: "Quick Fix Plumbing, this is Mike. How can I help you today?"

tools:
  calendar:
    enabled: true
    slot_duration: 60
  faq:
    entries:
      - question: "Do you handle emergencies?"
        answer: "Yes, we offer 24/7 emergency service. There's a $50 after-hours fee."
      - question: "What areas do you service?"
        answer: "We service the greater Chicago area including all suburbs."
```

### Law Office

```yaml
business:
  name: "Johnson & Associates Law"
  type: "legal"
  timezone: "America/Los_Angeles"

agent:
  name: "Patricia"
  personality: "professional, discreet, helpful"
  greeting: "Johnson and Associates, Patricia speaking. How may I direct your call?"

tools:
  calendar:
    enabled: true
    slot_duration: 60
  faq:
    entries:
      - question: "What types of cases do you handle?"
        answer: "We specialize in family law, estate planning, and civil litigation."
```

---

## Environment Variables

Some values can be overridden via environment variables:

| Config Path | Environment Variable |
|-------------|---------------------|
| Google Calendar ID | `GOOGLE_CALENDAR_ID` |
| Service Account File | `GOOGLE_SERVICE_ACCOUNT_FILE` |

---

## Validating Configuration

Test your configuration:

```bash
python -c "
import yaml
with open('config.yaml') as f:
    config = yaml.safe_load(f)
print('✅ Config valid')
print(f'Business: {config.get(\"business\", {}).get(\"name\")}')
print(f'Agent: {config.get(\"agent\", {}).get(\"name\")}')
"
```

---

## Hot Reloading

The server loads `config.yaml` at startup. To apply changes:

1. Edit `config.yaml`
2. Restart the server: `Ctrl+C` then `uvicorn app.main:app --port 5000`

For development with auto-reload:
```bash
uvicorn app.main:app --port 5000 --reload
