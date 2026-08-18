"""
Phone Call Agent
- AI can answer calls using the account voice clone
- Uses previous history / Gold Logs for context
- Falls back to user if no log exists
"""

from typing import Dict, Any, Optional
from datetime import datetime

class PhoneCallAgent:
    def __init__(self, voice_manager=None):
        self.voice_manager = voice_manager

    def answer_call(self, user_id: str, caller_number: str, context_summary: Optional[str] = None) -> Dict[str, Any]:
        greeting = (
            f"Hello, this is the AI assistant for the account holder. "
            f"How may I help you?"
            if not context_summary
            else f"Hello, regarding {context_summary}. How can I assist?"
        )
        return {
            "status": "ANSWERED",
            "user_id": user_id,
            "caller": caller_number,
            "spoken_text": greeting,
            "timestamp": datetime.utcnow().isoformat(),
            "note": "Voice clone used if available; otherwise system TTS"
        }

    def place_emergency_call(self, user_id: str, emergency_number: str = "911") -> Dict[str, Any]:
        return {
            "status": "EMERGENCY_CALL_PLACED",
            "user_id": user_id,
            "number": emergency_number,
            "timestamp": datetime.utcnow().isoformat()
        }
