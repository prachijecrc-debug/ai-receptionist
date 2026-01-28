"""
Calendar Service - Google Calendar Integration

Handles appointment checking and booking via Google Calendar API.
"""

import os
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# Flag to track if Google Calendar is available
GOOGLE_CALENDAR_AVAILABLE = False

try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    GOOGLE_CALENDAR_AVAILABLE = True
except ImportError:
    logger.warning("Google Calendar libraries not installed. Calendar features disabled.")


class CalendarService:
    """
    Service for managing appointments via Google Calendar.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the calendar service.
        
        Args:
            config: Configuration dictionary from config.yaml
        """
        self.config = config
        self.calendar_config = config.get("tools", {}).get("calendar", {})
        self.business_config = config.get("business", {})
        
        # Calendar settings
        self.calendar_id = os.getenv("GOOGLE_CALENDAR_ID", "primary")
        self.service_account_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")
        self.slot_duration = self.calendar_config.get("slot_duration", 30)
        self.timezone = self.business_config.get("timezone", "UTC")
        
        # Initialize Google Calendar service
        self.service = None
        if GOOGLE_CALENDAR_AVAILABLE and self.calendar_config.get("enabled", False):
            self._init_google_service()
    
    def _init_google_service(self):
        """Initialize the Google Calendar API service."""
        try:
            if os.path.exists(self.service_account_file):
                credentials = service_account.Credentials.from_service_account_file(
                    self.service_account_file,
                    scopes=['https://www.googleapis.com/auth/calendar']
                )
                self.service = build('calendar', 'v3', credentials=credentials)
                logger.info("Google Calendar service initialized successfully")
            else:
                logger.warning(f"Service account file not found: {self.service_account_file}")
        except Exception as e:
            logger.error(f"Failed to initialize Google Calendar: {e}")
            self.service = None
    
    def is_available(self) -> bool:
        """Check if calendar service is available."""
        return self.service is not None
    
    async def check_availability(self, date_str: str, time_str: str) -> str:
        """
        Check if a specific time slot is available.
        
        Args:
            date_str: Date in YYYY-MM-DD format
            time_str: Time in HH:MM format (24-hour)
            
        Returns:
            String describing availability status
        """
        if not self.is_available():
            return "Calendar service is not configured. Please contact the office directly."
        
        try:
            # Parse the datetime
            dt_start = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            dt_end = dt_start + timedelta(minutes=self.slot_duration)
            
            # Check business hours
            day_of_week = dt_start.strftime("%A").lower()
            business_hours = self.business_config.get("hours", {}).get(day_of_week, "closed")
            
            if business_hours == "closed":
                return f"Sorry, we're closed on {dt_start.strftime('%A')}s."
            
            # Parse business hours
            if "-" in business_hours:
                open_time, close_time = business_hours.split("-")
                open_dt = datetime.strptime(f"{date_str} {open_time}", "%Y-%m-%d %H:%M")
                close_dt = datetime.strptime(f"{date_str} {close_time}", "%Y-%m-%d %H:%M")
                
                if dt_start < open_dt or dt_end > close_dt:
                    return f"That time is outside our business hours ({business_hours}). Would you like a different time?"
            
            # Check if date is in the past
            if dt_start < datetime.now():
                return "That time has already passed. Would you like to schedule for a future date?"
            
            # Query Google Calendar for conflicts
            body = {
                "timeMin": dt_start.isoformat() + "Z",
                "timeMax": dt_end.isoformat() + "Z",
                "items": [{"id": self.calendar_id}]
            }
            
            events = self.service.freebusy().query(body=body).execute()
            busy_slots = events.get('calendars', {}).get(self.calendar_id, {}).get('busy', [])
            
            if not busy_slots:
                formatted_time = dt_start.strftime("%I:%M %p")
                formatted_date = dt_start.strftime("%B %d")
                return f"Great news! {formatted_time} on {formatted_date} is available. Would you like me to book that for you?"
            else:
                return f"Sorry, that time slot is already booked. Would you like to try a different time?"
                
        except ValueError as e:
            logger.error(f"Date/time parsing error: {e}")
            return "I had trouble understanding that date or time. Could you please specify it again?"
        except HttpError as e:
            logger.error(f"Google Calendar API error: {e}")
            return "I'm having trouble checking the calendar right now. Please try again in a moment."
        except Exception as e:
            logger.error(f"Calendar check error: {e}")
            return "I encountered an error checking availability. Please contact the office directly."
    
    async def book_appointment(
        self,
        date_str: str,
        time_str: str,
        name: str,
        phone: str,
        reason: Optional[str] = None
    ) -> str:
        """
        Book an appointment.
        
        Args:
            date_str: Date in YYYY-MM-DD format
            time_str: Time in HH:MM format (24-hour)
            name: Patient/customer name
            phone: Contact phone number
            reason: Reason for appointment (optional)
            
        Returns:
            String confirming booking or error message
        """
        if not self.is_available():
            return "Calendar service is not configured. Please contact the office directly to book."
        
        try:
            # Parse the datetime
            dt_start = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            dt_end = dt_start + timedelta(minutes=self.slot_duration)
            
            # First, verify the slot is still available
            body = {
                "timeMin": dt_start.isoformat() + "Z",
                "timeMax": dt_end.isoformat() + "Z",
                "items": [{"id": self.calendar_id}]
            }
            
            events = self.service.freebusy().query(body=body).execute()
            busy_slots = events.get('calendars', {}).get(self.calendar_id, {}).get('busy', [])
            
            if busy_slots:
                return "Sorry, that slot was just booked by someone else. Would you like to try a different time?"
            
            # Build the event description
            description_parts = [f"Phone: {phone}"]
            if reason:
                description_parts.append(f"Reason: {reason}")
            description_parts.append("Booked via AI Receptionist")
            
            # Create the calendar event
            event = {
                'summary': f'Appointment: {name}',
                'description': '\n'.join(description_parts),
                'start': {
                    'dateTime': dt_start.isoformat(),
                    'timeZone': self.timezone,
                },
                'end': {
                    'dateTime': dt_end.isoformat(),
                    'timeZone': self.timezone,
                },
            }
            
            created_event = self.service.events().insert(
                calendarId=self.calendar_id,
                body=event
            ).execute()
            
            logger.info(f"Created appointment: {created_event.get('id')} for {name}")
            
            formatted_time = dt_start.strftime("%I:%M %p")
            formatted_date = dt_start.strftime("%A, %B %d")
            
            return f"Your appointment is confirmed for {formatted_time} on {formatted_date}. We'll see you then, {name}!"
            
        except ValueError as e:
            logger.error(f"Date/time parsing error: {e}")
            return "I had trouble with that date or time. Could you please confirm the details?"
        except HttpError as e:
            logger.error(f"Google Calendar API error: {e}")
            return "I'm having trouble booking right now. Please try again or call us directly."
        except Exception as e:
            logger.error(f"Booking error: {e}")
            return "I encountered an error while booking. Please contact the office directly."
    
    async def get_next_available(self, preferred_date: Optional[str] = None) -> str:
        """
        Find the next available appointment slot.
        
        Args:
            preferred_date: Optional preferred date in YYYY-MM-DD format
            
        Returns:
            String describing next available slot
        """
        if not self.is_available():
            return "Calendar service is not configured."
        
        try:
            # Start from preferred date or today
            if preferred_date:
                start_date = datetime.strptime(preferred_date, "%Y-%m-%d")
            else:
                start_date = datetime.now()
            
            # Look up to 14 days ahead
            for day_offset in range(14):
                check_date = start_date + timedelta(days=day_offset)
                day_of_week = check_date.strftime("%A").lower()
                
                # Skip closed days
                business_hours = self.business_config.get("hours", {}).get(day_of_week, "closed")
                if business_hours == "closed":
                    continue
                
                # Parse business hours
                if "-" in business_hours:
                    open_time, close_time = business_hours.split("-")
                    open_hour, open_min = map(int, open_time.split(":"))
                    close_hour, close_min = map(int, close_time.split(":"))
                    
                    # Check each slot during business hours
                    current_time = check_date.replace(hour=open_hour, minute=open_min)
                    end_time = check_date.replace(hour=close_hour, minute=close_min)
                    
                    while current_time + timedelta(minutes=self.slot_duration) <= end_time:
                        # Skip past times
                        if current_time < datetime.now():
                            current_time += timedelta(minutes=self.slot_duration)
                            continue
                        
                        # Check availability
                        date_str = current_time.strftime("%Y-%m-%d")
                        time_str = current_time.strftime("%H:%M")
                        
                        result = await self.check_availability(date_str, time_str)
                        if "available" in result.lower():
                            return f"The next available slot is {current_time.strftime('%I:%M %p')} on {current_time.strftime('%A, %B %d')}. Would you like me to book it?"
                        
                        current_time += timedelta(minutes=self.slot_duration)
            
            return "I couldn't find any available slots in the next two weeks. Would you like me to check further out?"
            
        except Exception as e:
            logger.error(f"Error finding next available: {e}")
            return "I had trouble checking availability. Please contact the office directly."


# Mock calendar service for testing without Google Calendar
class MockCalendarService:
    """
    Mock calendar service for testing without Google Calendar configured.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.booked_slots = set()  # Store booked slots for mock
        logger.info("Using mock calendar service (no Google Calendar configured)")
    
    def is_available(self) -> bool:
        return True
    
    async def check_availability(self, date_str: str, time_str: str) -> str:
        """Mock availability check."""
        slot_key = f"{date_str}_{time_str}"
        
        if slot_key in self.booked_slots:
            return f"Sorry, {time_str} on {date_str} is already booked. Would you like a different time?"
        
        try:
            dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            formatted_time = dt.strftime("%I:%M %p")
            formatted_date = dt.strftime("%B %d")
            return f"Great news! {formatted_time} on {formatted_date} is available. Would you like me to book that for you?"
        except ValueError:
            return "I had trouble understanding that date or time. Could you please specify it again?"
    
    async def book_appointment(
        self,
        date_str: str,
        time_str: str,
        name: str,
        phone: str,
        reason: Optional[str] = None
    ) -> str:
        """Mock appointment booking."""
        slot_key = f"{date_str}_{time_str}"
        
        if slot_key in self.booked_slots:
            return "Sorry, that slot was just booked. Would you like a different time?"
        
        self.booked_slots.add(slot_key)
        
        try:
            dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            formatted_time = dt.strftime("%I:%M %p")
            formatted_date = dt.strftime("%A, %B %d")
            return f"Your appointment is confirmed for {formatted_time} on {formatted_date}. We'll see you then, {name}!"
        except ValueError:
            return "I had trouble with that date or time. Please contact the office directly."


def create_calendar_service(config: Dict[str, Any]) -> CalendarService:
    """
    Create and return a calendar service instance.
    
    Uses real Google Calendar if configured, otherwise returns mock service.
    """
    service = CalendarService(config)
    
    if service.is_available():
        return service
    else:
        logger.info("Falling back to mock calendar service")
        return MockCalendarService(config)
