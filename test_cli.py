#!/usr/bin/env python3
"""
AI Receptionist - CLI Test Tool

Test the AI receptionist without needing Twilio or phone calls.
Supports text-only mode and optional TTS output.

Usage:
    python test_cli.py              # Text-only mode
    python test_cli.py --tts        # With speech output
    python test_cli.py --verbose    # Debug logging
"""

import os
import sys
import asyncio
import argparse
import logging
from datetime import datetime
from typing import List, Dict

import yaml
from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.llm_service import create_llm_service
from app.tts_service import create_tts_service
from app.calendar_service import create_calendar_service

load_dotenv()


def load_config(config_path: str = "config.yaml") -> Dict:
    """Load configuration from YAML file."""
    try:
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        print(f"⚠️  Config file not found: {config_path}")
        return {}
    except Exception as e:
        print(f"❌ Error loading config: {e}")
        return {}


def print_banner(config: Dict):
    """Print welcome banner."""
    business_name = config.get("business", {}).get("name", "AI Receptionist")
    agent_name = config.get("agent", {}).get("name", "Assistant")
    
    print("\n" + "=" * 60)
    print(f"🎙️  {business_name} - CLI Test Mode")
    print("=" * 60)
    print(f"Agent: {agent_name}")
    print(f"Type 'quit' or 'exit' to end the conversation")
    print(f"Type 'clear' to reset conversation history")
    print(f"Type 'help' for available commands")
    print("=" * 60 + "\n")


def print_help():
    """Print available commands."""
    print("\n📋 Available Commands:")
    print("  quit, exit    - End the conversation")
    print("  clear         - Reset conversation history")
    print("  history       - Show conversation history")
    print("  config        - Show current configuration")
    print("  help          - Show this help message")
    print("")


async def play_audio(audio_bytes: bytes):
    """
    Play audio bytes through the system speaker.
    Requires sounddevice and numpy.
    """
    try:
        import sounddevice as sd
        import numpy as np
        
        # Convert mulaw to PCM
        # mulaw is 8-bit, need to decode it
        import audioop
        pcm_data = audioop.ulaw2lin(audio_bytes, 2)
        
        # Convert to numpy array
        audio_array = np.frombuffer(pcm_data, dtype=np.int16)
        
        # Play at 8kHz
        sd.play(audio_array, samplerate=8000)
        sd.wait()
        
    except ImportError:
        print("⚠️  Audio playback requires: pip install sounddevice numpy")
    except Exception as e:
        print(f"⚠️  Audio playback error: {e}")


async def main():
    """Main CLI conversation loop."""
    parser = argparse.ArgumentParser(description="AI Receptionist CLI Test Tool")
    parser.add_argument("--tts", action="store_true", help="Enable text-to-speech output")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable debug logging")
    parser.add_argument("--config", "-c", default="config.yaml", help="Config file path")
    args = parser.parse_args()
    
    # Configure logging
    log_level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Load configuration
    config = load_config(args.config)
    if not config:
        print("❌ Failed to load configuration. Using defaults.")
        config = {
            "business": {"name": "Test Business"},
            "agent": {"name": "Assistant", "greeting": "Hello! How can I help you?"},
            "tools": {"calendar": {"enabled": True}}
        }
    
    # Print banner
    print_banner(config)
    
    # Check API keys
    groq_key = os.getenv("GROQ_API_KEY")
    if not groq_key:
        print("❌ GROQ_API_KEY not set. LLM will not work.")
        print("   Set it in your .env file or environment.")
        return
    
    # Initialize services
    print("🔄 Initializing services...")
    llm_service = create_llm_service(config)
    calendar_service = create_calendar_service(config)
    
    tts_service = None
    if args.tts:
        cartesia_key = os.getenv("CARTESIA_API_KEY")
        if cartesia_key:
            tts_service = create_tts_service(config)
            print("✅ TTS enabled")
        else:
            print("⚠️  CARTESIA_API_KEY not set. TTS disabled.")
    
    # Register tools
    llm_service.register_tool_handler("check_availability", calendar_service.check_availability)
    llm_service.register_tool_handler("book_appointment", calendar_service.book_appointment)
    
    print("✅ Services initialized\n")
    
    # Print greeting
    greeting = llm_service.get_greeting()
    print(f"🤖 {config.get('agent', {}).get('name', 'Agent')}: {greeting}\n")
    
    if tts_service and args.tts:
        audio = await tts_service.synthesize(greeting)
        if audio:
            await play_audio(audio)
    
    # Conversation state
    conversation_history: List[Dict[str, str]] = []
    
    # Main loop
    while True:
        try:
            # Get user input
            user_input = input("👤 You: ").strip()
            
            if not user_input:
                continue
            
            # Handle commands
            if user_input.lower() in ["quit", "exit"]:
                print("\n👋 Goodbye!")
                break
            
            if user_input.lower() == "clear":
                conversation_history.clear()
                print("🗑️  Conversation history cleared.\n")
                continue
            
            if user_input.lower() == "history":
                if not conversation_history:
                    print("📜 No conversation history yet.\n")
                else:
                    print("\n📜 Conversation History:")
                    for msg in conversation_history:
                        role = "🤖" if msg["role"] == "assistant" else "👤"
                        print(f"  {role} {msg['role'].title()}: {msg['content'][:100]}...")
                    print("")
                continue
            
            if user_input.lower() == "config":
                print(f"\n⚙️  Current Configuration:")
                print(f"  Business: {config.get('business', {}).get('name', 'N/A')}")
                print(f"  Agent: {config.get('agent', {}).get('name', 'N/A')}")
                print(f"  LLM Model: {config.get('llm', {}).get('model', 'llama3-8b-8192')}")
                print(f"  Calendar: {'Enabled' if config.get('tools', {}).get('calendar', {}).get('enabled') else 'Disabled'}")
                print("")
                continue
            
            if user_input.lower() == "help":
                print_help()
                continue
            
            # Process with LLM
            print("🔄 Thinking...")
            
            context = {
                "current_datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            response, conversation_history = await llm_service.process_message(
                user_input,
                conversation_history,
                context
            )
            
            # Print response
            agent_name = config.get("agent", {}).get("name", "Agent")
            print(f"\n🤖 {agent_name}: {response}\n")
            
            # Play TTS if enabled
            if tts_service and args.tts:
                audio = await tts_service.synthesize(response)
                if audio:
                    await play_audio(audio)
            
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")
            if args.verbose:
                import traceback
                traceback.print_exc()
            print("")


if __name__ == "__main__":
    asyncio.run(main())
