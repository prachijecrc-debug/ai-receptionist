# Troubleshooting Guide

This guide helps diagnose and fix common issues with the AI Receptionist.

## Quick Diagnostics

### Health Check

```bash
# Check if server is running
curl http://localhost:5000/health
```

Expected response:
```json
{
  "status": "healthy",
  "services": {
    "llm": true,
    "stt": true,
    "tts": true,
    "calendar": true
  }
}
```

### Test CLI

```bash
python test_cli.py --verbose
```

---

## Common Issues

### 1. "GROQ_API_KEY not set"

**Symptoms:**
- CLI test fails immediately
- Error: "GROQ_API_KEY not set. LLM will not work."

**Solutions:**
1. Create `.env` file if it doesn't exist:
   ```bash
   cp .env.example .env
   ```

2. Add your Groq API key:
   ```ini
   GROQ_API_KEY=gsk_your_key_here
   ```

3. Verify the key starts with `gsk_`

4. Check for extra spaces or quotes in the value

---

### 2. "Connection to Deepgram failed"

**Symptoms:**
- No transcription happening
- WebSocket errors in logs

**Solutions:**
1. Verify API key is correct
2. Check Deepgram account has credits
3. Test connection:
   ```bash
   curl -X POST "https://api.deepgram.com/v1/listen" \
     -H "Authorization: Token $DEEPGRAM_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{"url": "https://example.com/audio.wav"}'
   ```

4. Check firewall allows WebSocket connections

---

### 3. "TTS not working"

**Symptoms:**
- No audio playback
- Errors about Cartesia

**Solutions:**
1. Verify Cartesia API key in `.env`
2. Check voice ID exists:
   - Go to [play.cartesia.ai](https://play.cartesia.ai)
   - Find a valid voice ID
   - Update `config.yaml`

3. Test TTS directly:
   ```bash
   curl -X POST "https://api.cartesia.ai/tts/bytes" \
     -H "X-API-Key: $CARTESIA_API_KEY" \
     -H "Cartesia-Version: 2024-06-10" \
     -H "Content-Type: application/json" \
     -d '{"model_id":"sonic-english","transcript":"Hello","voice":{"mode":"id","id":"79a125e8-cd45-4c13-8a67-188112f4dd22"},"output_format":{"container":"raw","encoding":"pcm_f32le","sample_rate":24000}}'
   ```

---

### 4. "Calendar not configured"

**Symptoms:**
- "Calendar service not configured" message
- Tool calls fail silently

**Solutions:**
1. Verify `service_account.json` exists in project root
2. Check JSON file is valid:
   ```bash
   python -c "import json; json.load(open('service_account.json'))"
   ```

3. Ensure calendar is shared with service account email
4. Verify `GOOGLE_CALENDAR_ID` in `.env`

---

### 5. "ngrok tunnel not found"

**Symptoms:**
- Twilio webhook fails
- "Could not connect to server"

**Solutions:**
1. Ensure ngrok is running:
   ```bash
   ngrok http 5000
   ```

2. Copy the HTTPS URL (not HTTP)
3. Update Twilio webhook URL
4. Note: ngrok URL changes each time you restart (unless you have a paid plan)

---

### 6. "No audio heard on call"

**Symptoms:**
- Call connects but no speech
- Twilio shows "connected" but silent

**Solutions:**
1. Check TTS is working (test with CLI)
2. Verify audio format is mulaw 8kHz
3. Check WebSocket is sending audio:
   ```python
   # Add debug logging in main.py
   logger.debug(f"Sending audio: {len(audio_bytes)} bytes")
   ```

4. Check Twilio media stream is active:
   ```python
   logger.info(f"Stream SID: {stream_sid}")
   ```

---

### 7. "High latency (>2 seconds)"

**Symptoms:**
- Long pauses between user speech and response
- Conversation feels unnatural

**Solutions:**
1. Check component latencies:
   ```python
   import time
   start = time.time()
   # ... operation ...
   logger.info(f"Operation took: {time.time() - start:.2f}s")
   ```

2. Common bottlenecks:
   - **STT:** Increase endpointing (faster speech detection)
   - **LLM:** Use smaller model (llama3-8b vs 70b)
   - **TTS:** Use streaming instead of REST
   - **Network:** Deploy closer to Twilio/API servers

3. Enable interim results for STT
4. Use streaming for all components

---

### 8. "Tool calls not working"

**Symptoms:**
- Agent says "let me check" but doesn't check
- Calendar operations fail

**Solutions:**
1. Verify tools are enabled in `config.yaml`:
   ```yaml
   tools:
     calendar:
       enabled: true
   ```

2. Check tool handlers are registered:
   ```python
   llm_service.register_tool_handler("check_availability", ...)
   ```

3. Enable debug logging:
   ```python
   logger.setLevel(logging.DEBUG)
   ```

4. Verify LLM model supports tool calling

---

### 9. "WebSocket disconnects"

**Symptoms:**
- Calls drop unexpectedly
- "WebSocket disconnected" in logs

**Solutions:**
1. Check for exceptions in logs
2. Implement reconnection logic
3. Add keepalive ping/pong
4. Check timeout settings:
   ```python
   # In STT service
   message = await asyncio.wait_for(ws.recv(), timeout=30.0)
   ```

5. Ensure server doesn't block event loop

---

### 10. "Config file not loading"

**Symptoms:**
- Default values used
- "Config file not found" warning

**Solutions:**
1. Verify `config.yaml` exists in project root
2. Check YAML syntax:
   ```bash
   python -c "import yaml; yaml.safe_load(open('config.yaml'))"
   ```

3. Common YAML errors:
   - Incorrect indentation
   - Missing colons
   - Unquoted special characters

---

## Debug Mode

### Enable Verbose Logging

```bash
# In .env
LOG_LEVEL=DEBUG

# Or when running
LOG_LEVEL=DEBUG uvicorn app.main:app --port 5000
```

### CLI Debug Mode

```bash
python test_cli.py --verbose
```

### Trace WebSocket Messages

Add to `main.py`:
```python
@app.websocket("/media-stream")
async def media_stream(websocket: WebSocket):
    # ... existing code ...
    
    while True:
        message = await websocket.receive_text()
        logger.debug(f"Received: {message[:200]}")  # Log first 200 chars
```

---

## Logs

### View Server Logs

```bash
# Local
uvicorn app.main:app --port 5000 2>&1 | tee server.log

# Docker
docker-compose logs -f

# Systemd
journalctl -u ai-receptionist -f
```

### Log Format

Logs include timestamp, logger name, level, and message:
```
2026-01-27 21:00:00 - app.main - INFO - WebSocket connection accepted
2026-01-27 21:00:01 - app.stt_service - DEBUG - Connected to Deepgram STT
2026-01-27 21:00:05 - app.llm_service - INFO - Processing message: "Is tomorrow at 2pm available?"
```

---

## Getting Help

### Information to Include

When reporting issues, include:
1. Error message (full traceback)
2. Steps to reproduce
3. Configuration (without API keys)
4. Relevant logs
5. Python version (`python --version`)

### Debug Checklist

- [ ] API keys are correct
- [ ] `.env` file exists
- [ ] `config.yaml` is valid YAML
- [ ] Server is running without errors
- [ ] ngrok is running (for Twilio)
- [ ] Twilio webhook URL is correct
- [ ] Calendar is shared with service account

---

## Error Reference

| Error | Cause | Solution |
|-------|-------|----------|
| `GROQ_API_KEY not set` | Missing env var | Add to `.env` |
| `Connection refused` | Server not running | Start with `uvicorn` |
| `403 Forbidden` | Calendar not shared | Share with service account |
| `Invalid API key` | Wrong key format | Check key value |
| `Timeout` | Network or API issue | Check connectivity |
| `JSON decode error` | Invalid config file | Fix YAML syntax |
| `Module not found` | Missing dependency | Run `pip install -r requirements.txt` |
