"""
Configuration settings for the TFT Bot.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum


class EconStrategy(Enum):
    """Economy strategy types."""
    AGGRESSIVE = "aggressive"  # Level fast, roll early
    STANDARD = "standard"      # Balance between econ and leveling
    GREEDY = "greedy"          # Maximize interest, slow roll


class PlayStyle(Enum):
    """Play style types."""
    FAST_8 = "fast_8"           # Rush to level 8
    SLOW_ROLL = "slow_roll"     # Stay low level, roll for 3-stars
    STANDARD = "standard"       # Standard leveling curve
    HYPER_ROLL = "hyper_roll"   # Hyper roll at level 5-6


@dataclass
class ScreenRegions:
    """Screen coordinates for different game regions (1920x1080 resolution)."""
    # Shop region
    shop_x: int = 485
    shop_y: int = 1040
    shop_width: int = 950
    shop_height: int = 100
    shop_slot_width: int = 190

    # Board region
    board_x: int = 340
    board_y: int = 340
    board_width: int = 1240
    board_height: int = 400
    hex_width: int = 110
    hex_height: int = 95

    # Bench region
    bench_x: int = 425
    bench_y: int = 775
    bench_width: int = 1050
    bench_height: int = 120
    bench_slot_width: int = 117

    # UI elements
    gold_region: tuple = (870, 880, 80, 30)
    level_region: tuple = (315, 880, 50, 30)
    xp_region: tuple = (365, 880, 80, 30)
    health_region: tuple = (760, 45, 60, 25)
    round_region: tuple = (760, 10, 60, 25)

    # Buttons
    buy_xp_button: tuple = (345, 950)
    refresh_button: tuple = (345, 1020)
    lock_button: tuple = (314, 875)

    # Item bench
    item_bench_x: int = 285
    item_bench_y: int = 520
    item_slot_size: int = 45


@dataclass
class BotConfig:
    """Main bot configuration."""
    # Screen settings
    screen_width: int = 1920
    screen_height: int = 1080
    screen_regions: ScreenRegions = field(default_factory=ScreenRegions)

    # Game settings
    econ_strategy: EconStrategy = EconStrategy.STANDARD
    play_style: PlayStyle = PlayStyle.STANDARD

    # Economy thresholds
    min_gold_to_roll: int = 50  # Minimum gold before rolling
    interest_breakpoints: List[int] = field(default_factory=lambda: [10, 20, 30, 40, 50])

    # Level thresholds for XP buying
    level_timing: Dict[int, int] = field(default_factory=lambda: {
        4: 6,   # Level 4 by round 2-1 (stage 2, round 1 = round 6)
        5: 9,   # Level 5 by round 2-4
        6: 13,  # Level 6 by round 3-2
        7: 18,  # Level 7 by round 4-1
        8: 24,  # Level 8 by round 5-1
        9: 32,  # Level 9 by round 6-1
    })

    # Roll down thresholds (when to spend all gold rolling)
    roll_down_levels: Dict[int, int] = field(default_factory=lambda: {
        6: 15,  # Roll at level 6 around round 3-5
        7: 21,  # Roll at level 7 around round 4-5
        8: 28,  # Roll at level 8 around round 5-5
    })

    # HP thresholds for emergency rolling
    hp_panic_threshold: int = 30
    hp_caution_threshold: int = 50

    # Timing settings (in seconds)
    action_delay: float = 0.1
    click_delay: float = 0.05
    scan_interval: float = 0.5

    # Champion prioritization
    prioritize_pairs: bool = True  # Prioritize buying pairs
    prioritize_synergies: bool = True  # Prioritize active synergies
    max_bench_size: int = 9

    # Item settings
    slam_items_early: bool = True  # Combine items early game
    prioritize_carry_items: bool = True

    # Debug settings
    debug_mode: bool = False
    save_screenshots: bool = False
    log_decisions: bool = True


# Default configuration instance
DEFAULT_CONFIG = BotConfig()


# Leveling cost reference
XP_COSTS = {
    2: 2,   # XP needed for level 2
    3: 2,
    4: 6,
    5: 10,
    6: 20,
    7: 36,
    8: 56,
    9: 80,
    10: 100,
}

# Roll odds by level (percentage for each cost tier: 1, 2, 3, 4, 5)
ROLL_ODDS = {
    1: [100, 0, 0, 0, 0],
    2: [100, 0, 0, 0, 0],
    3: [75, 25, 0, 0, 0],
    4: [55, 30, 15, 0, 0],
    5: [45, 33, 20, 2, 0],
    6: [30, 40, 25, 5, 0],
    7: [19, 35, 30, 15, 1],
    8: [18, 25, 32, 22, 3],
    9: [10, 20, 25, 35, 10],
    10: [5, 10, 20, 40, 25],
}
