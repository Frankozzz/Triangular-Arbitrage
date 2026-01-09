"""
Utility functions for TFT Bot.
"""

import logging
import sys
import os
from datetime import datetime
from typing import Optional


def setup_logging(
    level: int = logging.INFO,
    log_file: Optional[str] = None,
    console: bool = True
) -> logging.Logger:
    """Set up logging configuration."""
    logger = logging.getLogger("tft_bot")
    logger.setLevel(level)

    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def create_log_filename() -> str:
    """Create a timestamped log filename."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return f"tft_bot_{timestamp}.log"


def ensure_directory(path: str) -> None:
    """Ensure a directory exists."""
    os.makedirs(path, exist_ok=True)


def calculate_round_number(stage: int, round_in_stage: int) -> int:
    """Calculate overall round number from stage and round."""
    rounds_per_stage = {
        1: 4,  # Stage 1 has 4 rounds (1-1 to 1-4)
        2: 7,  # Stages 2+ have 7 rounds
        3: 7,
        4: 7,
        5: 7,
        6: 7,
        7: 7,
    }

    total = 0
    for s in range(1, stage):
        total += rounds_per_stage.get(s, 7)
    total += round_in_stage

    return total


def round_to_stage(round_number: int) -> tuple:
    """Convert overall round number to stage and round."""
    if round_number <= 4:
        return 1, round_number

    remaining = round_number - 4
    stage = 2 + (remaining - 1) // 7
    round_in_stage = ((remaining - 1) % 7) + 1

    return stage, round_in_stage


def format_gold(gold: int) -> str:
    """Format gold display."""
    interest = min(gold // 10, 5)
    return f"{gold}g (+{interest})"


def format_health(health: int) -> str:
    """Format health display with color indicator."""
    if health > 70:
        status = "healthy"
    elif health > 40:
        status = "caution"
    else:
        status = "danger"
    return f"{health} HP ({status})"


def format_level(level: int, xp: int, xp_needed: int) -> str:
    """Format level display."""
    return f"Lvl {level} ({xp}/{xp_needed} XP)"


class Timer:
    """Simple timer utility."""

    def __init__(self):
        self.start_time = None
        self.elapsed = 0

    def start(self):
        """Start the timer."""
        self.start_time = datetime.now()

    def stop(self) -> float:
        """Stop the timer and return elapsed seconds."""
        if self.start_time:
            self.elapsed = (datetime.now() - self.start_time).total_seconds()
            self.start_time = None
        return self.elapsed

    def get_elapsed(self) -> float:
        """Get current elapsed time."""
        if self.start_time:
            return (datetime.now() - self.start_time).total_seconds()
        return self.elapsed


class RollingAverage:
    """Calculate rolling average for metrics."""

    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.values = []

    def add(self, value: float):
        """Add a value to the rolling average."""
        self.values.append(value)
        if len(self.values) > self.window_size:
            self.values.pop(0)

    def get(self) -> float:
        """Get the current rolling average."""
        if not self.values:
            return 0.0
        return sum(self.values) / len(self.values)


def validate_screen_resolution(width: int, height: int) -> bool:
    """Validate screen resolution is supported."""
    supported = [
        (1920, 1080),
        (2560, 1440),
        (3840, 2160),
    ]
    return (width, height) in supported


def scale_coordinates(x: int, y: int, from_res: tuple, to_res: tuple) -> tuple:
    """Scale coordinates from one resolution to another."""
    scale_x = to_res[0] / from_res[0]
    scale_y = to_res[1] / from_res[1]
    return int(x * scale_x), int(y * scale_y)
