"""
STT Service - Deepgram Speech-to-Text Integration

Handles real-time speech recognition with barge-in detection for the AI receptionist.
Uses Deepgram's WebSocket API for low-latency transcription.
"""

import os
import json
import asyncio
import logging
import base64
from typing import Dict, Any, Optional, Callable, Awaitable
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# Flag to track if Deepgram is available
DEEPGRAM_AVAILABLE = False

try:
    import websockets
    DEEPGRAM_AVAILABLE = True
except ImportError:
    logger.warning("websockets library not installed. STT features may be limited.")


class STTService:
    """
    Service for real-time speech-to-text using Deepgram API.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the STT service.
        
        Args:
            config: Configuration dictionary from config.yaml
        """
        self.config = config
        self.stt_config = config.get("stt", {})
        self.barge_in_config = config.get("barge_in", {})
        
        # API configuration
        self.api_key = os.getenv("DEEPGRAM_API_KEY")
        self.ws_url = "wss://api.deepgram.com/v1/listen"
        
        # STT settings
        self.model = self.stt_config.get("model", "nova-2")
        self.language = self.stt_config.get("language", "en-US")
        self.punctuate = self.stt_config.get("punctuate", True)
        self.endpointing = self.stt_config.get("endpointing", 300)
        self.interim_results = self.stt_config.get("interim_results", True)
        
        # Barge-in settings
        self.barge_in_enabled = self.barge_in_config.get("enabled", True)
        self.min_speech_duration = self.barge_in_config.get("min_speech_duration", 200)
        
        # Callback handlers
        self.on_transcript: Optional[Callable[[str, bool], Awaitable[None]]] = None
        self.on_speech_started: Optional[Callable[[], Awaitable[None]]] = None
        self.on_utterance_end: Optional[Callable[[], Awaitable[None]]] = None
        
        # Connection state
        self._ws: Optional[Any] = None
        self._is_connected = False
        self._receive_task: Optional[asyncio.Task] = None
        
        if not self.api_key:
            logger.warning("DEEPGRAM_API_KEY not set. STT will not work.")
    
    def is_available(self) -> bool:
        """Check if STT service is available."""
        return self.api_key is not None and DEEPGRAM_AVAILABLE
    
    def _build_ws_url(self) -> str:
        """Build the Deepgram WebSocket URL with query parameters."""
        params = [
            f"model={self.model}",
            f"language={self.language}",
            f"punctuate={str(self.punctuate).lower()}",
            f"endpointing={self.endpointing}",
            f"interim_results={str(self.interim_results).lower()}",
            "encoding=mulaw",
            "sample_rate=8000",
            "channels=1",
            "utterance_end_ms=1000",  # Detect end of utterance
            "vad_events=true",  # Voice activity detection events
        ]
        return f"{self.ws_url}?{'&'.join(params)}"
    
    async def connect(self):
        """Establish WebSocket connection to Deepgram."""
        if not self.is_available():
            logger.error("STT service not available (no API key)")
            return False
        
        try:
            url = self._build_ws_url()
            headers = {
                "Authorization": f"Token {self.api_key}"
            }
            
            self._ws = await websockets.connect(
                url,
                extra_headers=headers,
                ping_interval=5,
                ping_timeout=20
            )
            
            self._is_connected = True
            logger.info("Connected to Deepgram STT")
            
            # Start receiving messages
            self._receive_task = asyncio.create_task(self._receive_loop())
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Deepgram: {e}")
            self._is_connected = False
            return False
    
    async def disconnect(self):
        """Close the WebSocket connection."""
        self._is_connected = False
        
        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass
        
        if self._ws:
            try:
                # Send close message to Deepgram
                await self._ws.send(json.dumps({"type": "CloseStream"}))
                await self._ws.close()
            except Exception as e:
                logger.debug(f"Error closing STT connection: {e}")
            finally:
                self._ws = None
        
        logger.info("Disconnected from Deepgram STT")
    
    async def send_audio(self, audio_data: bytes):
        """
        Send audio data to Deepgram for transcription.
        
        Args:
            audio_data: Raw audio bytes (mulaw 8kHz)
        """
        if not self._is_connected or not self._ws:
            return
        
        try:
            await self._ws.send(audio_data)
        except Exception as e:
            logger.error(f"Error sending audio to Deepgram: {e}")
            self._is_connected = False
    
    async def send_audio_base64(self, audio_base64: str):
        """
        Send base64-encoded audio to Deepgram.
        
        Args:
            audio_base64: Base64 encoded audio string
        """
        try:
            audio_bytes = base64.b64decode(audio_base64)
            await self.send_audio(audio_bytes)
        except Exception as e:
            logger.error(f"Error decoding base64 audio: {e}")
    
    async def _receive_loop(self):
        """Background task to receive messages from Deepgram."""
        try:
            while self._is_connected and self._ws:
                try:
                    message = await asyncio.wait_for(
                        self._ws.recv(),
                        timeout=30.0
                    )
                    await self._handle_message(message)
                except asyncio.TimeoutError:
                    # Send keepalive
                    if self._ws:
                        await self._ws.send(json.dumps({"type": "KeepAlive"}))
                except Exception as e:
                    if self._is_connected:
                        logger.error(f"Error receiving from Deepgram: {e}")
                    break
                    
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"STT receive loop error: {e}")
        finally:
            self._is_connected = False
    
    async def _handle_message(self, message: str):
        """
        Handle a message from Deepgram.
        
        Args:
            message: JSON message string
        """
        try:
            data = json.loads(message)
            msg_type = data.get("type", "")
            
            if msg_type == "Results":
                # Transcription result
                channel = data.get("channel", {})
                alternatives = channel.get("alternatives", [])
                
                if alternatives:
                    transcript = alternatives[0].get("transcript", "")
                    is_final = data.get("is_final", False)
                    speech_final = data.get("speech_final", False)
                    
                    if transcript and self.on_transcript:
                        await self.on_transcript(transcript, is_final or speech_final)
            
            elif msg_type == "SpeechStarted":
                # Voice activity detected - caller started speaking
                logger.debug("Speech started detected")
                if self.barge_in_enabled and self.on_speech_started:
                    await self.on_speech_started()
            
            elif msg_type == "UtteranceEnd":
                # End of utterance detected
                logger.debug("Utterance end detected")
                if self.on_utterance_end:
                    await self.on_utterance_end()
            
            elif msg_type == "Metadata":
                # Connection metadata
                logger.debug(f"Deepgram metadata: {data}")
            
            elif msg_type == "Error":
                # Error from Deepgram
                logger.error(f"Deepgram error: {data}")
                
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON from Deepgram: {message[:100]}")
        except Exception as e:
            logger.error(f"Error handling Deepgram message: {e}")
    
    def set_transcript_callback(self, callback: Callable[[str, bool], Awaitable[None]]):
        """
        Set callback for transcript events.
        
        Args:
            callback: Async function(transcript: str, is_final: bool)
        """
        self.on_transcript = callback
    
    def set_speech_started_callback(self, callback: Callable[[], Awaitable[None]]):
        """
        Set callback for speech started events (barge-in detection).
        
        Args:
            callback: Async function called when caller starts speaking
        """
        self.on_speech_started = callback
    
    def set_utterance_end_callback(self, callback: Callable[[], Awaitable[None]]):
        """
        Set callback for utterance end events.
        
        Args:
            callback: Async function called when utterance ends
        """
        self.on_utterance_end = callback


class MockSTTService:
    """
    Mock STT service for testing without Deepgram.
    Simulates transcription from console input.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.on_transcript: Optional[Callable] = None
        self.on_speech_started: Optional[Callable] = None
        self.on_utterance_end: Optional[Callable] = None
        logger.info("Using mock STT service (console input)")
    
    def is_available(self) -> bool:
        return True
    
    async def connect(self) -> bool:
        logger.info("[MOCK STT] Connected")
        return True
    
    async def disconnect(self):
        logger.info("[MOCK STT] Disconnected")
    
    async def send_audio(self, audio_data: bytes):
        """Mock - does nothing with audio."""
        pass
    
    async def send_audio_base64(self, audio_base64: str):
        """Mock - does nothing with audio."""
        pass
    
    async def simulate_transcript(self, text: str):
        """
        Simulate receiving a transcript (for testing).
        
        Args:
            text: Simulated transcript text
        """
        if self.on_transcript:
            await self.on_transcript(text, True)
    
    def set_transcript_callback(self, callback):
        self.on_transcript = callback
    
    def set_speech_started_callback(self, callback):
        self.on_speech_started = callback
    
    def set_utterance_end_callback(self, callback):
        self.on_utterance_end = callback


def create_stt_service(config: Dict[str, Any]):
    """
    Create and return an STT service instance.
    
    Uses real Deepgram if API key is configured, otherwise returns mock service.
    """
    service = STTService(config)
    
    if service.is_available():
        return service
    else:
        logger.info("Falling back to mock STT service")
        return MockSTTService(config)
