"""
Game state detection module for TFT.
Uses screen capture and image recognition to detect game state.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from enum import Enum

try:
    import cv2
    import numpy as np
    from PIL import Image
    import mss
    import pytesseract
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("Install with: pip install opencv-python numpy pillow mss pytesseract")

from .config import BotConfig, ScreenRegions
from .champion_data import Champion, CHAMPIONS, Trait


logger = logging.getLogger(__name__)


class GamePhase(Enum):
    """Current game phase."""
    LOADING = "loading"
    CAROUSEL = "carousel"
    PLANNING = "planning"
    COMBAT = "combat"
    ITEM_SELECTION = "item_selection"
    AUGMENT_SELECTION = "augment_selection"
    POST_GAME = "post_game"
    UNKNOWN = "unknown"


class Stage(Enum):
    """Game stages."""
    STAGE_1 = 1  # PvE rounds
    STAGE_2 = 2
    STAGE_3 = 3
    STAGE_4 = 4
    STAGE_5 = 5
    STAGE_6 = 6
    STAGE_7 = 7


@dataclass
class ShopChampion:
    """Champion in the shop."""
    name: str
    cost: int
    slot_index: int
    is_pair: bool = False  # Already have one on board/bench


@dataclass
class BoardUnit:
    """Unit on the board."""
    champion: Champion
    star_level: int
    position: Tuple[int, int]  # (row, col)
    items: List[str] = field(default_factory=list)


@dataclass
class BenchUnit:
    """Unit on the bench."""
    champion: Champion
    star_level: int
    slot_index: int
    items: List[str] = field(default_factory=list)


@dataclass
class GameState:
    """Complete game state at a point in time."""
    # Economy
    gold: int = 0
    level: int = 1
    xp: int = 0
    xp_to_level: int = 2

    # Health
    health: int = 100
    streak: int = 0  # Win/loss streak

    # Round info
    stage: int = 1
    round: int = 1
    round_number: int = 1  # Overall round count

    # Phase
    phase: GamePhase = GamePhase.UNKNOWN
    time_remaining: float = 0

    # Units
    board_units: List[BoardUnit] = field(default_factory=list)
    bench_units: List[BenchUnit] = field(default_factory=list)
    shop_champions: List[ShopChampion] = field(default_factory=list)

    # Items
    item_bench: List[str] = field(default_factory=list)

    # Traits
    active_traits: Dict[Trait, int] = field(default_factory=dict)

    # Shop state
    shop_locked: bool = False

    def get_board_size(self) -> int:
        """Get number of units on board."""
        return len(self.board_units)

    def get_bench_size(self) -> int:
        """Get number of units on bench."""
        return len(self.bench_units)

    def get_total_units(self) -> int:
        """Get total units owned."""
        return self.get_board_size() + self.get_bench_size()

    def get_interest(self) -> int:
        """Calculate interest from current gold."""
        return min(self.gold // 10, 5)

    def can_level_up(self) -> bool:
        """Check if can buy XP."""
        return self.gold >= 4 and self.level < 10

    def can_refresh(self) -> bool:
        """Check if can refresh shop."""
        return self.gold >= 2

    def get_unit_count(self, champion_name: str) -> int:
        """Get count of a specific champion across board and bench."""
        count = 0
        for unit in self.board_units:
            if unit.champion.name == champion_name:
                if unit.star_level == 1:
                    count += 1
                elif unit.star_level == 2:
                    count += 3
                elif unit.star_level == 3:
                    count += 9

        for unit in self.bench_units:
            if unit.champion.name == champion_name:
                if unit.star_level == 1:
                    count += 1
                elif unit.star_level == 2:
                    count += 3
                elif unit.star_level == 3:
                    count += 9

        return count

    def has_pair(self, champion_name: str) -> bool:
        """Check if we have a pair (2 copies) of a champion."""
        count = self.get_unit_count(champion_name)
        return count >= 2 and count < 3


class GameStateDetector:
    """Detects game state from screen capture."""

    def __init__(self, config: BotConfig):
        self.config = config
        self.regions = config.screen_regions
        self.sct = None

    def initialize(self):
        """Initialize screen capture."""
        self.sct = mss.mss()
        logger.info("Game state detector initialized")

    def capture_screen(self) -> np.ndarray:
        """Capture the full screen."""
        monitor = self.sct.monitors[1]  # Primary monitor
        screenshot = self.sct.grab(monitor)
        img = np.array(screenshot)
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def capture_region(self, region: Tuple[int, int, int, int]) -> np.ndarray:
        """Capture a specific region of the screen."""
        x, y, w, h = region
        monitor = {"left": x, "top": y, "width": w, "height": h}
        screenshot = self.sct.grab(monitor)
        img = np.array(screenshot)
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def detect_text(self, image: np.ndarray) -> str:
        """Extract text from image using OCR."""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # Apply threshold to improve OCR
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
        text = pytesseract.image_to_string(thresh, config='--psm 7')
        return text.strip()

    def detect_number(self, image: np.ndarray) -> int:
        """Extract a number from image."""
        text = self.detect_text(image)
        # Extract only digits
        digits = ''.join(filter(str.isdigit, text))
        return int(digits) if digits else 0

    def detect_gold(self, screen: np.ndarray) -> int:
        """Detect current gold amount."""
        region = self.regions.gold_region
        gold_img = screen[region[1]:region[1]+region[3],
                         region[0]:region[0]+region[2]]
        return self.detect_number(gold_img)

    def detect_level(self, screen: np.ndarray) -> int:
        """Detect current player level."""
        region = self.regions.level_region
        level_img = screen[region[1]:region[1]+region[3],
                          region[0]:region[0]+region[2]]
        return self.detect_number(level_img)

    def detect_health(self, screen: np.ndarray) -> int:
        """Detect current health."""
        region = self.regions.health_region
        health_img = screen[region[1]:region[1]+region[3],
                           region[0]:region[0]+region[2]]
        return self.detect_number(health_img)

    def detect_round(self, screen: np.ndarray) -> Tuple[int, int]:
        """Detect current stage and round (e.g., 3-2)."""
        region = self.regions.round_region
        round_img = screen[region[1]:region[1]+region[3],
                          region[0]:region[0]+region[2]]
        text = self.detect_text(round_img)

        # Parse stage-round format (e.g., "3-2")
        if '-' in text:
            parts = text.split('-')
            try:
                stage = int(parts[0])
                round_num = int(parts[1])
                return stage, round_num
            except (ValueError, IndexError):
                pass

        return 1, 1

    def detect_phase(self, screen: np.ndarray) -> GamePhase:
        """Detect current game phase."""
        # Check for carousel (distinct visual)
        # Check for augment selection
        # Check for planning phase timer
        # Check for combat phase

        # Simple heuristic based on screen regions
        # This would need template matching for accurate detection

        # Default to planning phase
        return GamePhase.PLANNING

    def detect_shop(self, screen: np.ndarray) -> List[ShopChampion]:
        """Detect champions in the shop."""
        shop = []

        for i in range(5):
            x = self.regions.shop_x + (i * self.regions.shop_slot_width)
            y = self.regions.shop_y
            w = self.regions.shop_slot_width
            h = self.regions.shop_height

            slot_img = screen[y:y+h, x:x+w]

            # Use template matching or ML model to identify champion
            # For now, this is a placeholder
            champion_name = self._identify_champion(slot_img)

            if champion_name and champion_name in CHAMPIONS:
                champ = CHAMPIONS[champion_name]
                shop.append(ShopChampion(
                    name=champion_name,
                    cost=champ.cost,
                    slot_index=i
                ))

        return shop

    def _identify_champion(self, image: np.ndarray) -> Optional[str]:
        """
        Identify a champion from their portrait image.
        This would use template matching or ML model in production.
        """
        # Placeholder - would need actual champion templates
        # or trained ML model for accurate identification

        # For now, return None (would be implemented with actual detection)
        return None

    def detect_board_units(self, screen: np.ndarray) -> List[BoardUnit]:
        """Detect units on the board."""
        units = []

        # Scan board hexes
        for row in range(4):  # 4 rows
            for col in range(7):  # 7 columns
                x = self.regions.board_x + (col * self.regions.hex_width)
                y = self.regions.board_y + (row * self.regions.hex_height)

                # Adjust for hex grid offset on odd rows
                if row % 2 == 1:
                    x += self.regions.hex_width // 2

                hex_img = screen[y:y+self.regions.hex_height,
                                x:x+self.regions.hex_width]

                unit_info = self._detect_unit_in_hex(hex_img)
                if unit_info:
                    champion_name, star_level, items = unit_info
                    if champion_name in CHAMPIONS:
                        units.append(BoardUnit(
                            champion=CHAMPIONS[champion_name],
                            star_level=star_level,
                            position=(row, col),
                            items=items
                        ))

        return units

    def detect_bench_units(self, screen: np.ndarray) -> List[BenchUnit]:
        """Detect units on the bench."""
        units = []

        for i in range(9):  # 9 bench slots
            x = self.regions.bench_x + (i * self.regions.bench_slot_width)
            y = self.regions.bench_y

            slot_img = screen[y:y+self.regions.bench_height,
                             x:x+self.regions.bench_slot_width]

            unit_info = self._detect_unit_in_hex(slot_img)
            if unit_info:
                champion_name, star_level, items = unit_info
                if champion_name in CHAMPIONS:
                    units.append(BenchUnit(
                        champion=CHAMPIONS[champion_name],
                        star_level=star_level,
                        slot_index=i,
                        items=items
                    ))

        return units

    def _detect_unit_in_hex(self, image: np.ndarray) -> Optional[Tuple[str, int, List[str]]]:
        """
        Detect unit information from a hex/slot image.
        Returns (champion_name, star_level, items) or None.
        """
        # Check if hex is empty
        if self._is_hex_empty(image):
            return None

        # Identify champion
        champion_name = self._identify_champion(image)
        if not champion_name:
            return None

        # Detect star level (1, 2, or 3)
        star_level = self._detect_star_level(image)

        # Detect items on unit
        items = self._detect_items_on_unit(image)

        return champion_name, star_level, items

    def _is_hex_empty(self, image: np.ndarray) -> bool:
        """Check if a hex is empty."""
        # Check for minimal variation (empty hex)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        std = np.std(gray)
        return std < 20  # Low variation = likely empty

    def _detect_star_level(self, image: np.ndarray) -> int:
        """Detect star level of a unit (1, 2, or 3 stars)."""
        # Would look for star indicators below the unit
        # Placeholder - return 1 star by default
        return 1

    def _detect_items_on_unit(self, image: np.ndarray) -> List[str]:
        """Detect items equipped on a unit."""
        # Would look for item icons on the unit
        # Placeholder - return empty list
        return []

    def detect_item_bench(self, screen: np.ndarray) -> List[str]:
        """Detect items on the item bench."""
        items = []

        # Scan item bench slots
        for row in range(2):
            for col in range(5):
                x = self.regions.item_bench_x + (col * self.regions.item_slot_size)
                y = self.regions.item_bench_y + (row * self.regions.item_slot_size)

                slot_img = screen[y:y+self.regions.item_slot_size,
                                 x:x+self.regions.item_slot_size]

                item_name = self._identify_item(slot_img)
                if item_name:
                    items.append(item_name)

        return items

    def _identify_item(self, image: np.ndarray) -> Optional[str]:
        """Identify an item from its icon."""
        # Would use template matching for items
        # Placeholder
        return None

    def get_game_state(self) -> GameState:
        """Get complete current game state."""
        screen = self.capture_screen()

        # Detect all components
        gold = self.detect_gold(screen)
        level = self.detect_level(screen)
        health = self.detect_health(screen)
        stage, round_num = self.detect_round(screen)
        phase = self.detect_phase(screen)
        shop = self.detect_shop(screen)
        board_units = self.detect_board_units(screen)
        bench_units = self.detect_bench_units(screen)
        item_bench = self.detect_item_bench(screen)

        # Calculate XP (would need detection)
        xp = 0
        xp_to_level = 4 if level < 4 else level * 4

        # Calculate active traits
        active_traits = self._calculate_traits(board_units)

        # Calculate overall round number
        round_number = (stage - 1) * 7 + round_num

        return GameState(
            gold=gold,
            level=level,
            xp=xp,
            xp_to_level=xp_to_level,
            health=health,
            stage=stage,
            round=round_num,
            round_number=round_number,
            phase=phase,
            board_units=board_units,
            bench_units=bench_units,
            shop_champions=shop,
            item_bench=item_bench,
            active_traits=active_traits
        )

    def _calculate_traits(self, board_units: List[BoardUnit]) -> Dict[Trait, int]:
        """Calculate active traits from board units."""
        trait_counts: Dict[Trait, int] = {}

        for unit in board_units:
            for trait in unit.champion.traits:
                trait_counts[trait] = trait_counts.get(trait, 0) + 1

        return trait_counts


# Mock game state for testing without screen capture
def create_mock_game_state(
    gold: int = 50,
    level: int = 6,
    health: int = 80,
    stage: int = 3,
    round: int = 2
) -> GameState:
    """Create a mock game state for testing."""
    return GameState(
        gold=gold,
        level=level,
        xp=0,
        xp_to_level=20,
        health=health,
        stage=stage,
        round=round,
        round_number=(stage - 1) * 7 + round,
        phase=GamePhase.PLANNING,
        board_units=[],
        bench_units=[],
        shop_champions=[
            ShopChampion(name="Jinx", cost=3, slot_index=0),
            ShopChampion(name="Warwick", cost=1, slot_index=1),
            ShopChampion(name="Akali", cost=2, slot_index=2),
            ShopChampion(name="Katarina", cost=3, slot_index=3),
            ShopChampion(name="Olaf", cost=4, slot_index=4),
        ],
        item_bench=["BFSword", "RecurveBow", "GiantsBelt"],
        active_traits={}
    )
