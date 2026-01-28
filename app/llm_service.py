"""
LLM Service - Groq Integration with Tool Calling

Handles conversation logic and tool execution for the AI receptionist.
"""

import os
import json
import logging
from typing import Optional, List, Dict, Any, Callable
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class LLMService:
    """
    Service for LLM-based conversation with tool calling support.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the LLM service.
        
        Args:
            config: Configuration dictionary from config.yaml
        """
        self.config = config
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        
        # LLM settings
        llm_config = config.get("llm", {})
        self.model = llm_config.get("model", "llama3-8b-8192")
        self.temperature = llm_config.get("temperature", 0.7)
        self.max_tokens = llm_config.get("max_tokens", 150)
        
        # Build system prompt from config
        self.system_prompt = self._build_system_prompt()
        
        # Tool definitions
        self.tools = self._build_tools()
        
        # Tool handlers (registered externally)
        self.tool_handlers: Dict[str, Callable] = {}
        
    def _build_system_prompt(self) -> str:
        """Build the system prompt from configuration."""
        business = self.config.get("business", {})
        agent = self.config.get("agent", {})
        style = agent.get("style", {})
        faq = self.config.get("tools", {}).get("faq", {})
        
        # Build FAQ context
        faq_text = ""
        if faq.get("enabled") and faq.get("entries"):
            faq_entries = "\n".join([
                f"Q: {e['question']}\nA: {e['answer']}"
                for e in faq.get("entries", [])
            ])
            faq_text = f"\n\nFREQUENTLY ASKED QUESTIONS:\n{faq_entries}"
        
        prompt = f"""You are '{agent.get("name", "Assistant")}', a {agent.get("personality", "helpful")} receptionist for '{business.get("name", "our business")}'.

BUSINESS TYPE: {business.get("type", "general")}
TIMEZONE: {business.get("timezone", "UTC")}

YOUR GUIDELINES:
1. Keep responses SHORT - maximum {style.get("max_sentences", 2)} sentences. This is a voice conversation.
2. Be {style.get("tone", "professional")} in your tone.
3. Ask ONE question at a time.
4. If the caller asks about availability, ALWAYS use the check_availability tool first.
5. Never assume a time slot is free without checking.
6. When booking, confirm all details before using the book_appointment tool.
7. Today's date context will be provided - use it for relative date references.
{faq_text}

IMPORTANT: You are on a phone call. Keep responses conversational and natural."""

        return prompt
    
    def _build_tools(self) -> List[Dict[str, Any]]:
        """Build tool definitions based on configuration."""
        tools = []
        tool_config = self.config.get("tools", {})
        
        # Calendar tools
        if tool_config.get("calendar", {}).get("enabled", False):
            tools.extend([
                {
                    "type": "function",
                    "function": {
                        "name": "check_availability",
                        "description": "Check if a specific date and time slot is available for booking.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "date_str": {
                                    "type": "string",
                                    "description": "The date to check in YYYY-MM-DD format"
                                },
                                "time_str": {
                                    "type": "string",
                                    "description": "The time to check in HH:MM format (24-hour)"
                                }
                            },
                            "required": ["date_str", "time_str"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "book_appointment",
                        "description": "Book an appointment for a caller.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "date_str": {
                                    "type": "string",
                                    "description": "The date in YYYY-MM-DD format"
                                },
                                "time_str": {
                                    "type": "string",
                                    "description": "The time in HH:MM format (24-hour)"
                                },
                                "name": {
                                    "type": "string",
                                    "description": "The caller's full name"
                                },
                                "phone": {
                                    "type": "string",
                                    "description": "The caller's phone number"
                                },
                                "reason": {
                                    "type": "string",
                                    "description": "The reason for the appointment (optional)"
                                }
                            },
                            "required": ["date_str", "time_str", "name", "phone"]
                        }
                    }
                }
            ])
        
        return tools
    
    def register_tool_handler(self, tool_name: str, handler: Callable):
        """
        Register a handler function for a tool.
        
        Args:
            tool_name: Name of the tool
            handler: Function to call when tool is invoked
        """
        self.tool_handlers[tool_name] = handler
        logger.info(f"Registered tool handler: {tool_name}")
    
    async def process_message(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]],
        context: Optional[Dict[str, Any]] = None
    ) -> tuple[str, List[Dict[str, str]]]:
        """
        Process a user message and generate a response.
        
        Args:
            user_message: The user's transcribed speech
            conversation_history: Previous messages in the conversation
            context: Additional context (e.g., current date/time)
            
        Returns:
            Tuple of (response_text, updated_conversation_history)
        """
        # Build context-aware system prompt
        system_content = self.system_prompt
        if context:
            if "current_datetime" in context:
                system_content += f"\n\nCURRENT DATE/TIME: {context['current_datetime']}"
        
        # Build messages array
        messages = [{"role": "system", "content": system_content}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_message})
        
        logger.debug(f"Processing message: {user_message[:50]}...")
        
        try:
            # Initial LLM call
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools if self.tools else None,
                tool_choice="auto" if self.tools else None,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            response_message = completion.choices[0].message
            
            # Check if tool calls are needed
            if response_message.tool_calls:
                # Add assistant's response with tool calls
                messages.append({
                    "role": "assistant",
                    "content": response_message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in response_message.tool_calls
                    ]
                })
                
                # Execute each tool call
                for tool_call in response_message.tool_calls:
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)
                    
                    logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
                    
                    # Execute the tool
                    if tool_name in self.tool_handlers:
                        try:
                            result = await self.tool_handlers[tool_name](**tool_args)
                        except Exception as e:
                            logger.error(f"Tool execution error: {e}")
                            result = f"Error executing {tool_name}: {str(e)}"
                    else:
                        result = f"Tool '{tool_name}' not available."
                    
                    logger.info(f"Tool result: {result}")
                    
                    # Add tool result to messages
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": str(result)
                    })
                
                # Get final response after tool execution
                final_completion = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )
                
                final_response = final_completion.choices[0].message.content
                
                # Update conversation history
                conversation_history.append({"role": "user", "content": user_message})
                conversation_history.append({"role": "assistant", "content": final_response})
                
                return final_response, conversation_history
            
            else:
                # No tool calls - direct response
                response_text = response_message.content
                
                # Update conversation history
                conversation_history.append({"role": "user", "content": user_message})
                conversation_history.append({"role": "assistant", "content": response_text})
                
                return response_text, conversation_history
                
        except Exception as e:
            logger.error(f"LLM processing error: {e}")
            error_response = "I'm sorry, I'm having trouble processing that. Could you please repeat?"
            conversation_history.append({"role": "user", "content": user_message})
            conversation_history.append({"role": "assistant", "content": error_response})
            return error_response, conversation_history
    
    def get_greeting(self) -> str:
        """Get the configured greeting message."""
        return self.config.get("agent", {}).get(
            "greeting",
            "Hello, how can I help you today?"
        )


# Convenience function for creating the service
def create_llm_service(config: Dict[str, Any]) -> LLMService:
    """Create and return an LLM service instance."""
    return LLMService(config)
