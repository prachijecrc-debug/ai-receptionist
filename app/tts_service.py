"""
TTS Service - Cartesia Text-to-Speech Integration

Handles text-to-speech conversion for the AI receptionist.
Supports both REST API and WebSocket streaming for low latency.
"""

import os
import asyncio
import logging
import base64
from typing import Dict, Any, Optional, AsyncGenerator
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class TTSService:
    """
    Service for text-to-speech using Cartesia API.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the TTS service.
        
        Args:
            config: Configuration dictionary from config.yaml
        """
        self.config = config
        self.voice_config = config.get("voice", {})
        
        # API configuration
        self.api_key = os.getenv("CARTESIA_API_KEY")
        self.api_url = "https://api.cartesia.ai/tts/bytes"
        self.ws_url = "wss://api.cartesia.ai/tts/websocket"
        
        # Voice settings
        self.voice_id = self.voice_config.get("voice_id", "79a125e8-cd45-4c13-8a67-188112f4dd22")
        self.speed = self.voice_config.get("speed", 1.0)
        self.model_id = "sonic-english"
        
        # Audio format for Twilio (mulaw 8kHz)
        self.output_format = {
            "container": "raw",
            "encoding": "mulaw",
            "sample_rate": 8000
        }
        
        # Check if API key is configured
        if not self.api_key:
            logger.warning("CARTESIA_API_KEY not set. TTS will not work.")
    
    def is_available(self) -> bool:
        """Check if TTS service is available."""
        return self.api_key is not None
    
    async def synthesize(self, text: str) -> Optional[bytes]:
        """
        Synthesize text to speech (REST API - simpler but higher latency).
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Audio bytes in mulaw format, or None on error
        """
        if not self.is_available():
            logger.error("TTS service not available (no API key)")
            return None
        
        if not text or not text.strip():
            logger.warning("Empty text provided to TTS")
            return None
        
        headers = {
            "X-API-Key": self.api_key,
            "Cartesia-Version": "2024-06-10",
            "Content-Type": "application/json"
        }
        
        body = {
            "model_id": self.model_id,
            "transcript": text,
            "voice": {
                "mode": "id",
                "id": self.voice_id
            },
            "output_format": self.output_format
        }
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.api_url,
                    headers=headers,
                    json=body
                )
                
                if response.status_code == 200:
                    logger.debug(f"TTS synthesized {len(text)} chars")
                    return response.content
                else:
                    logger.error(f"TTS API error: {response.status_code} - {response.text}")
                    return None
                    
        except httpx.TimeoutException:
            logger.error("TTS request timed out")
            return None
        except Exception as e:
            logger.error(f"TTS synthesis error: {e}")
            return None
    
    async def synthesize_streaming(self, text: str) -> AsyncGenerator[bytes, None]:
        """
        Synthesize text to speech with streaming (lower latency).
        
        Args:
            text: Text to convert to speech
            
        Yields:
            Audio byte chunks in mulaw format
        """
        if not self.is_available():
            logger.error("TTS service not available (no API key)")
            return
        
        if not text or not text.strip():
            logger.warning("Empty text provided to TTS")
            return
        
        headers = {
            "X-API-Key": self.api_key,
            "Cartesia-Version": "2024-06-10",
            "Content-Type": "application/json"
        }
        
        body = {
            "model_id": self.model_id,
            "transcript": text,
            "voice": {
                "mode": "id",
                "id": self.voice_id
            },
            "output_format": self.output_format
        }
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream(
                    "POST",
                    self.api_url,
                    headers=headers,
                    json=body
                ) as response:
                    if response.status_code == 200:
                        async for chunk in response.aiter_bytes(chunk_size=1024):
                            if chunk:
                                yield chunk
                    else:
                        logger.error(f"TTS streaming error: {response.status_code}")
                        
        except httpx.TimeoutException:
            logger.error("TTS streaming timed out")
        except Exception as e:
            logger.error(f"TTS streaming error: {e}")
    
    async def synthesize_to_base64(self, text: str) -> Optional[str]:
        """
        Synthesize text and return base64 encoded audio.
        Useful for sending directly to Twilio.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Base64 encoded audio string, or None on error
        """
        audio_bytes = await self.synthesize(text)
        if audio_bytes:
            return base64.b64encode(audio_bytes).decode("utf-8")
        return None
    
    async def stream_to_twilio(
        self,
        text: str,
        websocket,
        stream_sid: str,
        chunk_size: int = 640
    ):
        """
        Stream TTS audio directly to a Twilio WebSocket.
        
        Args:
            text: Text to synthesize
            websocket: Twilio WebSocket connection
            stream_sid: Twilio stream SID
            chunk_size: Size of audio chunks (default 640 = 40ms at 8kHz mulaw)
        """
        if not self.is_available():
            logger.error("TTS service not available")
            return
        
        try:
            audio_buffer = b""
            
            async for chunk in self.synthesize_streaming(text):
                audio_buffer += chunk
                
                # Send complete chunks to Twilio
                while len(audio_buffer) >= chunk_size:
                    audio_chunk = audio_buffer[:chunk_size]
                    audio_buffer = audio_buffer[chunk_size:]
                    
                    # Encode and send to Twilio
                    payload = base64.b64encode(audio_chunk).decode("utf-8")
                    await websocket.send_json({
                        "event": "media",
                        "streamSid": stream_sid,
                        "media": {
                            "payload": payload
                        }
                    })
            
            # Send any remaining audio
            if audio_buffer:
                payload = base64.b64encode(audio_buffer).decode("utf-8")
                await websocket.send_json({
                    "event": "media",
                    "streamSid": stream_sid,
                    "media": {
                        "payload": payload
                    }
                })
                
            # Send mark to indicate end of speech
            await websocket.send_json({
                "event": "mark",
                "streamSid": stream_sid,
                "mark": {
                    "name": "speech_end"
                }
            })
            
            logger.debug(f"Streamed TTS for: {text[:50]}...")
            
        except Exception as e:
            logger.error(f"Error streaming to Twilio: {e}")


# Mock TTS service for testing
class MockTTSService:
    """
    Mock TTS service that prints to console instead of generating audio.
    Useful for CLI testing without Cartesia API key.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        logger.info("Using mock TTS service (no audio output)")
    
    def is_available(self) -> bool:
        return True
    
    async def synthesize(self, text: str) -> Optional[bytes]:
        """Mock synthesis - just log the text."""
        logger.info(f"[MOCK TTS] Would speak: {text}")
        print(f"\n🔊 Agent: {text}\n")
        # Return empty audio
        return b""
    
    async def synthesize_streaming(self, text: str) -> AsyncGenerator[bytes, None]:
        """Mock streaming synthesis."""
        logger.info(f"[MOCK TTS] Would stream: {text}")
        print(f"\n🔊 Agent: {text}\n")
        yield b""
    
    async def synthesize_to_base64(self, text: str) -> Optional[str]:
        """Mock base64 synthesis."""
        await self.synthesize(text)
        return ""
    
    async def stream_to_twilio(self, text: str, websocket, stream_sid: str, chunk_size: int = 640):
        """Mock Twilio streaming."""
        await self.synthesize(text)


def create_tts_service(config: Dict[str, Any]) -> TTSService:
    """
    Create and return a TTS service instance.
    
    Uses real Cartesia if API key is configured, otherwise returns mock service.
    """
    service = TTSService(config)
    
    if service.is_available():
        return service
    else:
        logger.info("Falling back to mock TTS service")
        return MockTTSService(config)
