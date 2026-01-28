# 🎙️ AI Receptionist

A low-latency, real-time voice agent for handling inbound phone calls. Perfect for medical offices, plumbers, law firms, and any SMB needing 24/7 phone coverage.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

## ✨ Features

- **🚀 Low Latency**: ~600-800ms end-to-end response time
- **🎯 Barge-In Support**: Handles interruptions naturally (stops speaking when caller interrupts)
- **📅 Calendar Integration**: Check availability and book appointments via Google Calendar
- **🔧 Configuration-Driven**: Easy client onboarding via YAML config
- **🧪 CLI Test Mode**: Test without Twilio or phone calls
- **📞 Production Ready**: Full Twilio integration for live phone calls

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│  CALLER SPEAKS → BOT RESPONDS                                           │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   DEEPGRAM   │→ │    GROQ      │→ │   CARTESIA   │→ │   TWILIO     │ │
│  │    (STT)     │  │    (LLM)     │  │    (TTS)     │  │   (Phone)    │ │
│  │   ~300ms     │  │  ~150-300ms  │  │   ~150ms     │  │   ~100ms     │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/nexobyte25-sudo/ai-receptionist.git
cd ai-receptionist
```

### 2. Install Dependencies

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 4. Test with CLI (No Phone Required)

```bash
python test_cli.py
```

### 5. Run Full Server (With Twilio)

```bash
# Terminal 1: Start server
uvicorn app.main:app --port 5000 --reload

# Terminal 2: Expose to internet
ngrok http 5000

# Configure Twilio webhook to: https://your-ngrok-url/incoming-call
```

## 📁 Project Structure

```
ai-receptionist/
├── README.md
├── LICENSE
├── requirements.txt
├── .env.example
├── .gitignore
├── config.yaml              # Client configuration
│
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI server
│   ├── llm_service.py       # Groq LLM with tools
│   ├── tts_service.py       # Cartesia text-to-speech
│   ├── stt_service.py       # Deepgram speech-to-text
│   └── calendar_service.py  # Google Calendar integration
│
├── test_cli.py              # CLI testing tool
│
└── docs/                    # Documentation
    ├── ARCHITECTURE.md
    ├── SETUP_APIS.md
    ├── SETUP_TWILIO.md
    ├── SETUP_GOOGLE_CALENDAR.md
    ├── CONFIGURATION.md
    ├── DEPLOYMENT.md
    └── TROUBLESHOOTING.md
```

## 🔑 Required API Keys

| Service | Purpose | Get Key |
|---------|---------|---------|
| **Groq** | LLM (Llama-3) | [console.groq.com](https://console.groq.com) |
| **Deepgram** | Speech-to-Text | [console.deepgram.com](https://console.deepgram.com) |
| **Cartesia** | Text-to-Speech | [cartesia.ai](https://cartesia.ai) |
| **Google Cloud** | Calendar API | [console.cloud.google.com](https://console.cloud.google.com) |
| **Twilio** | Phone Calls | [twilio.com](https://www.twilio.com) |

See [docs/SETUP_APIS.md](docs/SETUP_APIS.md) for detailed setup instructions.

## ⚙️ Configuration

Edit `config.yaml` to customize for your client:

```yaml
business:
  name: "Bothell Family Dentistry"
  timezone: "America/Los_Angeles"

agent:
  name: "Sarah"
  personality: "warm, professional, concise"
  greeting: "Hi, thanks for calling! How can I help you today?"

voice:
  voice_id: "79a125e8-cd45-4c13-8a67-188112f4dd22"
```

See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for all options.

## 🧪 Testing Modes

| Mode | Command | Requirements |
|------|---------|--------------|
| **CLI (text only)** | `python test_cli.py` | Groq API key |
| **CLI + voice** | `python test_cli.py --tts` | + Cartesia API key |
| **Full phone** | `uvicorn app.main:app` | All API keys + Twilio |

## 📊 Latency Breakdown

| Component | Latency | Notes |
|-----------|---------|-------|
| Deepgram STT | ~300ms | End of speech to transcript |
| Groq LLM | ~150-300ms | First token in ~100ms |
| Cartesia TTS | ~150ms | First audio chunk |
| Twilio Network | ~100ms | To caller's phone |
| **Total** | **~600-800ms** | Competitive with best-in-class |

## 🚀 Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for:
- Local development
- Docker deployment
- Cloud platforms (Render, Railway, AWS)

## 🤝 Contributing

Contributions are welcome! Please read the documentation before submitting PRs.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [Deepgram](https://deepgram.com) - Fast speech-to-text
- [Groq](https://groq.com) - Lightning-fast LLM inference
- [Cartesia](https://cartesia.ai) - Low-latency text-to-speech
- [Twilio](https://twilio.com) - Programmable voice
