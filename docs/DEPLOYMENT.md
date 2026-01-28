# Deployment Guide

This guide covers deploying the AI Receptionist to various environments.

## Deployment Options

| Platform | Difficulty | Cost | Best For |
|----------|------------|------|----------|
| **Local (ngrok)** | Easy | Free | Development, testing |
| **Render** | Easy | Free tier available | Quick deployment |
| **Railway** | Easy | $5/month | Simple projects |
| **AWS EC2** | Medium | Pay per use | Production |
| **Docker** | Medium | Varies | Self-hosted |

---

## Local Development

### Prerequisites
- Python 3.10+
- ngrok account

### Steps

```bash
# 1. Clone and setup
git clone https://github.com/nexobyte25-sudo/ai-receptionist.git
cd ai-receptionist

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 5. Start the server
uvicorn app.main:app --port 5000 --reload

# 6. In another terminal, start ngrok
ngrok http 5000

# 7. Configure Twilio webhook with ngrok URL
```

---

## Deploy to Render

[Render](https://render.com) offers easy deployment with a free tier.

### Step 1: Prepare Repository

Ensure your repository has:
- `requirements.txt`
- `config.yaml`
- No secrets in code

### Step 2: Create render.yaml

Create `render.yaml` in project root:

```yaml
services:
  - type: web
    name: ai-receptionist
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: GROQ_API_KEY
        sync: false
      - key: DEEPGRAM_API_KEY
        sync: false
      - key: CARTESIA_API_KEY
        sync: false
      - key: GOOGLE_CALENDAR_ID
        sync: false
```

### Step 3: Deploy

1. Go to [render.com](https://render.com)
2. Connect your GitHub repository
3. Click **New** → **Web Service**
4. Select your repository
5. Configure environment variables
6. Click **Create Web Service**

### Step 4: Configure Twilio

Update Twilio webhook to:
```
https://your-app.onrender.com/incoming-call
```

---

## Deploy to Railway

[Railway](https://railway.app) is another simple platform.

### Step 1: Install Railway CLI

```bash
npm install -g @railway/cli
railway login
```

### Step 2: Initialize Project

```bash
cd ai-receptionist
railway init
```

### Step 3: Add Environment Variables

```bash
railway variables set GROQ_API_KEY=your_key
railway variables set DEEPGRAM_API_KEY=your_key
railway variables set CARTESIA_API_KEY=your_key
```

### Step 4: Deploy

```bash
railway up
```

### Step 5: Get URL

```bash
railway domain
```

Update Twilio webhook with this URL.

---

## Deploy to AWS EC2

For production deployments with more control.

### Step 1: Launch EC2 Instance

1. Go to AWS Console → EC2
2. Launch instance:
   - **AMI:** Ubuntu 22.04 LTS
   - **Instance type:** t3.small (minimum)
   - **Storage:** 20 GB
3. Configure security group:
   - SSH (22): Your IP
   - HTTP (80): Anywhere
   - HTTPS (443): Anywhere
   - Custom TCP (5000): Anywhere (or restrict to Twilio IPs)

### Step 2: Connect and Setup

```bash
ssh -i your-key.pem ubuntu@your-instance-ip

# Update system
sudo apt update && sudo apt upgrade -y

# Install Python
sudo apt install python3.10 python3.10-venv python3-pip -y

# Clone repository
git clone https://github.com/nexobyte25-sudo/ai-receptionist.git
cd ai-receptionist

# Setup virtual environment
python3.10 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create .env file
nano .env
# Add your API keys
```

### Step 3: Setup Systemd Service

Create `/etc/systemd/system/ai-receptionist.service`:

```ini
[Unit]
Description=AI Receptionist
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/ai-receptionist
Environment="PATH=/home/ubuntu/ai-receptionist/venv/bin"
ExecStart=/home/ubuntu/ai-receptionist/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 5000
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl enable ai-receptionist
sudo systemctl start ai-receptionist
sudo systemctl status ai-receptionist
```

### Step 4: Setup Nginx (Optional)

For HTTPS support:

```bash
sudo apt install nginx certbot python3-certbot-nginx -y

# Configure nginx
sudo nano /etc/nginx/sites-available/ai-receptionist
```

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/ai-receptionist /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx

# Get SSL certificate
sudo certbot --nginx -d your-domain.com
```

---

## Docker Deployment

### Create Dockerfile

```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5000"]
```

### Create docker-compose.yaml

```yaml
version: '3.8'

services:
  ai-receptionist:
    build: .
    ports:
      - "5000:5000"
    environment:
      - GROQ_API_KEY=${GROQ_API_KEY}
      - DEEPGRAM_API_KEY=${DEEPGRAM_API_KEY}
      - CARTESIA_API_KEY=${CARTESIA_API_KEY}
      - GOOGLE_CALENDAR_ID=${GOOGLE_CALENDAR_ID}
    volumes:
      - ./config.yaml:/app/config.yaml
      - ./service_account.json:/app/service_account.json
    restart: unless-stopped
```

### Build and Run

```bash
# Build
docker-compose build

# Run
docker-compose up -d

# View logs
docker-compose logs -f
```

---

## Environment Variables for Production

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | Yes | LLM API key |
| `DEEPGRAM_API_KEY` | Yes | STT API key |
| `CARTESIA_API_KEY` | Yes | TTS API key |
| `GOOGLE_CALENDAR_ID` | No | Calendar ID |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | No | Path to JSON key |
| `PORT` | No | Server port (default: 5000) |
| `LOG_LEVEL` | No | Logging level (default: INFO) |
| `ENVIRONMENT` | No | development/production |

---

## Production Checklist

### Security
- [ ] Use HTTPS (SSL certificate)
- [ ] Validate Twilio webhook signatures
- [ ] Don't expose .env or service_account.json
- [ ] Set up firewall rules
- [ ] Use secrets manager for API keys

### Reliability
- [ ] Set up health checks
- [ ] Configure auto-restart on crash
- [ ] Set up log rotation
- [ ] Monitor error rates

### Performance
- [ ] Use production ASGI server (uvicorn with workers)
- [ ] Consider load balancing for high traffic
- [ ] Monitor response latency

### Monitoring
- [ ] Set up application logging
- [ ] Configure alerts for errors
- [ ] Track call metrics
- [ ] Monitor API usage/costs

---

## Scaling

### Horizontal Scaling

The application is stateless, so you can run multiple instances:

```bash
# With uvicorn workers
uvicorn app.main:app --host 0.0.0.0 --port 5000 --workers 4
```

### Load Balancing

For high traffic, use a load balancer:
- AWS ALB
- Nginx upstream
- HAProxy

### Caching

Consider caching for:
- FAQ responses
- Calendar availability (short TTL)
- Voice synthesis (if using same phrases)
