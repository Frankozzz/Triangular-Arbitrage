"""
TFT Auto-Play Bot
A script that plays Teamfight Tactics optimally using screen detection and automation.
"""

__version__ = "1.0.0"
__author__ = "TFT Bot"

from .config import BotConfig
from .game_state import GameState
from .decision_engine import DecisionEngine
from .input_controller import InputController
