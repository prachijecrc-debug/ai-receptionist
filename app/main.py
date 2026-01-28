"""
AI Receptionist - Main FastAPI Server

The orchestrator that connects Twilio, Deepgram, Groq, and Cartesia
for real-time voice conversations.
"""

import os
import json
import asyncio
import logging
from datetime import datetime
from contextlib import asynccontextmanager
from typing import Dict, Any

import yaml
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import Response, JSONResponse
from dotenv import load_dotenv

from app.llm_service import create_llm_service
from app.tts_service import create_tts_service
from app.stt_service import create_stt_service
from app.calendar_service import create_calendar_service

load_dotenv()

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Global configuration
CONFIG: Dict[str, Any] = {}


def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """Load configuration from YAML file."""
    try:
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logger.warning(f"Config file not found: {config_path}, using defaults")
        return {}
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        return {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global CONFIG
    
    # Startup
    logger.info("Starting AI Receptionist server...")
    CONFIG = load_config()
    logger.info(f"Loaded config for: {CONFIG.get('business', {}).get('name', 'Unknown Business')}")
    
    yield
    
    # Shutdown
    logger.info("Shutting down AI Receptionist server...")


# Create FastAPI app
app = FastAPI(
    title="AI Receptionist",
    description="Low-latency voice agent for handling inbound calls",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "AI Receptionist",
        "business": CONFIG.get("business", {}).get("name", "Not configured")
    }


@app.get("/health")
async def health():
    """Detailed health check."""
    return {
        "status": "healthy",
        "services": {
            "llm": bool(os.getenv("GROQ_API_KEY")),
            "stt": bool(os.getenv("DEEPGRAM_API_KEY")),
            "tts": bool(os.getenv("CARTESIA_API_KEY")),
            "calendar": os.path.exists(os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json"))
        }
    }


@app.post("/incoming-call")
async def incoming_call(request: Request):
    """
    Twilio webhook for incoming calls.
    Returns TwiML to connect the call to our WebSocket stream.
    """
    host = request.headers.get("host", "localhost")
    
    # Get greeting from config
    greeting = CONFIG.get("agent", {}).get(
        "greeting",
        "Hello, thanks for calling. How can I help you today?"
    )
    
    # Build TwiML response
    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say>{greeting}</Say>
    <Connect>
        <Stream url="wss://{host}/media-stream" />
    </Connect>
</Response>"""
    
    logger.info(f"Incoming call - connecting to wss://{host}/media-stream")
    return Response(content=twiml, media_type="application/xml")


@app.websocket("/media-stream")
async def media_stream(websocket: WebSocket):
    """
    WebSocket endpoint for Twilio media streams.
    Handles bidirectional audio streaming with real-time transcription and response.
    """
    await websocket.accept()
    logger.info("WebSocket connection accepted")
    
    # Initialize services
    llm_service = create_llm_service(CONFIG)
    tts_service = create_tts_service(CONFIG)
    stt_service = create_stt_service(CONFIG)
    calendar_service = create_calendar_service(CONFIG)
    
    # Register calendar tools with LLM
    llm_service.register_tool_handler("check_availability", calendar_service.check_availability)
    llm_service.register_tool_handler("book_appointment", calendar_service.book_appointment)
    
    # Session state
    stream_sid = None
    conversation_history = []
    is_speaking = False
    pending_transcript = ""
    
    async def handle_barge_in():
        """Handle caller interruption - stop current TTS."""
        nonlocal is_speaking
        if is_speaking:
            logger.info("Barge-in detected - stopping TTS")
            is_speaking = False
            # Send clear message to Twilio to stop audio
            try:
                await websocket.send_json({
                    "event": "clear",
                    "streamSid": stream_sid
                })
            except Exception as e:
                logger.error(f"Error sending clear event: {e}")
    
    async def handle_transcript(transcript: str, is_final: bool):
        """Handle transcription results from STT."""
        nonlocal pending_transcript, is_speaking
        
        if not is_final:
            # Interim result - accumulate
            pending_transcript = transcript
            return
        
        # Final transcript
        if not transcript.strip():
            return
        
        logger.info(f"User said: {transcript}")
        
        # Stop any ongoing TTS
        if is_speaking:
            await handle_barge_in()
        
        # Get current datetime for context
        context = {
            "current_datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S %Z")
        }
        
        # Process with LLM
        try:
            response, conversation_history_updated = await llm_service.process_message(
                transcript,
                conversation_history,
                context
            )
            conversation_history.clear()
            conversation_history.extend(conversation_history_updated)
            
            logger.info(f"Agent response: {response}")
            
            # Speak the response
            is_speaking = True
            await tts_service.stream_to_twilio(response, websocket, stream_sid)
            is_speaking = False
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            is_speaking = True
            await tts_service.stream_to_twilio(
                "I'm sorry, I had trouble understanding. Could you repeat that?",
                websocket,
                stream_sid
            )
            is_speaking = False
        
        pending_transcript = ""
    
    async def handle_utterance_end():
        """Handle end of caller utterance."""
        nonlocal pending_transcript
        if pending_transcript.strip():
            await handle_transcript(pending_transcript, True)
            pending_transcript = ""
    
    # Set up STT callbacks
    stt_service.set_transcript_callback(handle_transcript)
    stt_service.set_speech_started_callback(handle_barge_in)
    stt_service.set_utterance_end_callback(handle_utterance_end)
    
    try:
        # Connect to STT service
        await stt_service.connect()
        
        # Main message loop
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            event = data.get("event", "")
            
            if event == "connected":
                logger.info("Twilio stream connected")
                
            elif event == "start":
                # Stream started - get stream SID
                stream_sid = data.get("start", {}).get("streamSid")
                logger.info(f"Stream started: {stream_sid}")
                
            elif event == "media":
                # Audio data from caller
                payload = data.get("media", {}).get("payload", "")
                if payload:
                    await stt_service.send_audio_base64(payload)
                    
            elif event == "mark":
                # Mark event (e.g., end of TTS playback)
                mark_name = data.get("mark", {}).get("name", "")
                logger.debug(f"Mark received: {mark_name}")
                
            elif event == "stop":
                # Stream stopped
                logger.info("Stream stopped")
                break
                
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        # Cleanup
        await stt_service.disconnect()
        logger.info("Session ended")


# CLI simulation endpoint for testing
@app.post("/simulate")
async def simulate_conversation(request: Request):
    """
    Simulate a conversation turn (for testing without Twilio).
    Send JSON: {"message": "user message here"}
    """
    try:
        body = await request.json()
        user_message = body.get("message", "")
        history = body.get("history", [])
        
        if not user_message:
            return JSONResponse(
                status_code=400,
                content={"error": "Message is required"}
            )
        
        # Initialize LLM service
        llm_service = create_llm_service(CONFIG)
        calendar_service = create_calendar_service(CONFIG)
        
        # Register tools
        llm_service.register_tool_handler("check_availability", calendar_service.check_availability)
        llm_service.register_tool_handler("book_appointment", calendar_service.book_appointment)
        
        # Get context
        context = {
            "current_datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        # Process message
        response, updated_history = await llm_service.process_message(
            user_message,
            history,
            context
        )
        
        return {
            "response": response,
            "history": updated_history
        }
        
    except Exception as e:
        logger.error(f"Simulation error: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", 5000))
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        reload=True
    )
