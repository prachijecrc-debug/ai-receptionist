# Architecture Overview

This document describes the system architecture of the AI Receptionist voice agent.

## System Overview

The AI Receptionist is a real-time voice agent that handles inbound phone calls. It uses a **bidirectional WebSocket pipeline** for low-latency communication.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         AI RECEPTIONIST ARCHITECTURE                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐             │
│   │ Caller  │────▶│ Twilio  │────▶│ Server  │────▶│Deepgram │             │
│   │ (Phone) │     │(PSTN/WS)│     │(FastAPI)│     │  (STT)  │             │
│   └─────────┘     └─────────┘     └─────────┘     └─────────┘             │
│        ▲                               │               │                   │
│        │                               │               │ Transcript        │
│        │                               ▼               ▼                   │
│   ┌─────────┐     ┌─────────┐     ┌─────────────────────────┐             │
│   │  Audio  │◀────│Cartesia │◀────│      Groq (LLM)         │             │
│   │ (mulaw) │     │  (TTS)  │     │   + Tool Execution      │             │
│   └─────────┘     └─────────┘     └─────────────────────────┘             │
│                                             │                              │
│                                             ▼                              │
│                                   ┌─────────────────┐                      │
│                                   │ Google Calendar │                      │
│                                   │   (Optional)    │                      │
│                                   └─────────────────┘                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Telephony Layer (Twilio)

**Purpose:** Connect phone calls to the internet.

**Flow:**
1. Caller dials the Twilio phone number
2. Twilio sends HTTP webhook to `/incoming-call`
3. Server responds with TwiML connecting to WebSocket
4. Twilio opens bidirectional WebSocket at `/media-stream`
5. Audio streams as base64-encoded mulaw (8kHz)

**Data Format:**
```json
{
  "event": "media",
  "streamSid": "MZ...",
  "media": {
    "payload": "base64_encoded_audio"
  }
}
```

### 2. Speech-to-Text (Deepgram)

**Purpose:** Convert audio to text in real-time.

**Key Features:**
- Model: Nova-2 (fastest, most accurate)
- Streaming WebSocket connection
- Voice Activity Detection (VAD)
- Endpointing (detects end of speech)
- Interim results for faster response

**Events:**
- `Results` - Transcription (interim or final)
- `SpeechStarted` - Caller started speaking (barge-in trigger)
- `UtteranceEnd` - Caller finished speaking

### 3. Language Model (Groq)

**Purpose:** Generate intelligent responses and decide tool usage.

**Key Features:**
- Model: Llama-3-8B (via Groq's LPU)
- Tool calling support
- Context-aware responses
- Short, conversational outputs

**Tool Calling Flow:**
```
User: "Is 2pm tomorrow available?"
     │
     ▼
┌─────────────────────────────────┐
│ LLM decides to call tool:       │
│ check_availability(             │
│   date="2026-01-28",            │
│   time="14:00"                  │
│ )                               │
└─────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────┐
│ Tool executes, returns:         │
│ "Available. The slot at 14:00   │
│  is open."                      │
└─────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────┐
│ LLM generates final response:   │
│ "Great news! 2pm tomorrow is    │
│  available. Would you like me   │
│  to book that for you?"         │
└─────────────────────────────────┘
```

### 4. Text-to-Speech (Cartesia)

**Purpose:** Convert text responses to natural speech.

**Key Features:**
- Model: Sonic (lowest latency)
- Streaming output
- mulaw format (8kHz) for Twilio
- Configurable voice ID

### 5. Calendar Integration (Google Calendar)

**Purpose:** Check availability and book appointments.

**Operations:**
- `check_availability(date, time)` - Query free/busy
- `book_appointment(date, time, name, phone)` - Create event

## Data Flow

### Complete Request Cycle

```
Time (ms)    Event
─────────────────────────────────────────────
   0         Caller finishes speaking
 300         Deepgram sends final transcript
 350         Server sends to Groq
 450         Groq returns tool call (if needed)
 500         Tool executes (calendar check)
 550         Groq generates final response
 600         Server sends to Cartesia
 650         First audio chunk to Twilio
 700         Caller hears first word
─────────────────────────────────────────────
Total: ~700ms end-to-end
```

## Barge-In (Interruption Handling)

When the caller interrupts while the agent is speaking:

```
┌─────────────────────────────────────────────────────────────┐
│ Agent: "I can check that for you. Let me look at—"         │
│                                                             │
│ [Caller interrupts]: "Actually, make it 3pm instead"        │
│                                                             │
│ 1. Deepgram detects 'SpeechStarted' event                  │
│ 2. Server sends {"event": "clear"} to Twilio               │
│ 3. Twilio stops playing audio immediately                   │
│ 4. Deepgram continues transcribing new input               │
│ 5. Normal processing continues with new request            │
└─────────────────────────────────────────────────────────────┘
```

## File Structure

```
app/
├── main.py              # FastAPI server, WebSocket handler
├── llm_service.py       # Groq integration, tool calling
├── stt_service.py       # Deepgram WebSocket client
├── tts_service.py       # Cartesia REST/streaming client
└── calendar_service.py  # Google Calendar API wrapper
```

## Configuration

All behavior is controlled via `config.yaml`:

```yaml
business:          # Business identity
agent:             # Agent personality
voice:             # TTS settings
llm:               # Model settings
stt:               # Transcription settings
tools:             # Enabled capabilities
barge_in:          # Interruption handling
```

## Scaling Considerations

For production deployment:

1. **Horizontal Scaling:** Stateless design allows multiple server instances
2. **Connection Pooling:** Keep WebSocket connections warm
3. **Caching:** Cache FAQ responses
4. **Rate Limiting:** Protect against abuse
5. **Monitoring:** Track latency metrics per component

## Security

1. **API Keys:** Stored in environment variables
2. **Twilio Validation:** Verify webhook signatures
3. **HTTPS:** All external communication encrypted
4. **No PII Logging:** Redact sensitive data from logs
