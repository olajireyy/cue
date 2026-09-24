"""
preferences.py - User preferences for keyword filtering and alarm settings.

Stores what keywords trigger scanning, what keywords to ignore,
and how alarms should behave. Loaded from config.json.
"""

from dataclasses import dataclass, asdict
import json


@dataclass
class UserPreferences:
    trigger_keywords: list[str]
    ignore_keywords: list[str]
    auto_alarm: bool = False
    reminder_minutes_before: int = 15

    @staticmethod
    def load_preferences(filepath: str) -> 'UserPreferences':
        with open(filepath, 'r') as f:
            data = json.load(f)
        return UserPreferences(**data)

    def save_preferences(self, filepath: str):
        with open(filepath, 'w') as f:
            json.dump(asdict(self), f, indent=4)
