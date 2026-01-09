"""
Input controller for TFT Bot.
Handles mouse and keyboard automation.
"""

import logging
import time
import random
from typing import Tuple, Optional
from dataclasses import dataclass

try:
    import pyautogui
except ImportError:
    print("Missing pyautogui. Install with: pip install pyautogui")
    pyautogui = None

from .config import BotConfig, ScreenRegions
from .decision_engine import Action, ActionType


logger = logging.getLogger(__name__)


@dataclass
class InputConfig:
    """Configuration for input controller."""
    # Timing
    click_delay: float = 0.05
    action_delay: float = 0.15
    drag_duration: float = 0.3

    # Human-like behavior
    add_randomness: bool = True
    random_offset: int = 5  # Pixel offset for clicks
    random_delay: float = 0.05  # Additional random delay

    # Safety
    fail_safe: bool = True  # PyAutoGUI failsafe (move to corner to stop)


class InputController:
    """Controls mouse and keyboard input for TFT."""

    def __init__(self, config: BotConfig):
        self.config = config
        self.regions = config.screen_regions
        self.input_config = InputConfig(
            click_delay=config.click_delay,
            action_delay=config.action_delay
        )

        # Configure pyautogui
        if pyautogui:
            pyautogui.FAILSAFE = self.input_config.fail_safe
            pyautogui.PAUSE = self.input_config.click_delay

    def _add_randomness(self, x: int, y: int) -> Tuple[int, int]:
        """Add random offset to coordinates for human-like behavior."""
        if self.input_config.add_randomness:
            offset = self.input_config.random_offset
            x += random.randint(-offset, offset)
            y += random.randint(-offset, offset)
        return x, y

    def _random_delay(self):
        """Add random delay between actions."""
        if self.input_config.add_randomness:
            time.sleep(random.uniform(0, self.input_config.random_delay))

    def click(self, x: int, y: int, clicks: int = 1, right_click: bool = False):
        """Click at coordinates."""
        if not pyautogui:
            logger.warning("PyAutoGUI not available")
            return

        x, y = self._add_randomness(x, y)
        button = 'right' if right_click else 'left'

        logger.debug(f"Clicking at ({x}, {y})")
        pyautogui.click(x, y, clicks=clicks, button=button)

        self._random_delay()
        time.sleep(self.input_config.action_delay)

    def double_click(self, x: int, y: int):
        """Double click at coordinates."""
        self.click(x, y, clicks=2)

    def drag(self, start: Tuple[int, int], end: Tuple[int, int]):
        """Drag from start to end coordinates."""
        if not pyautogui:
            return

        start = self._add_randomness(*start)
        end = self._add_randomness(*end)

        logger.debug(f"Dragging from {start} to {end}")
        pyautogui.moveTo(start[0], start[1])
        time.sleep(0.05)
        pyautogui.drag(
            end[0] - start[0],
            end[1] - start[1],
            duration=self.input_config.drag_duration
        )

        self._random_delay()
        time.sleep(self.input_config.action_delay)

    def press_key(self, key: str):
        """Press a keyboard key."""
        if not pyautogui:
            return

        logger.debug(f"Pressing key: {key}")
        pyautogui.press(key)
        time.sleep(self.input_config.action_delay)

    def hotkey(self, *keys):
        """Press a hotkey combination."""
        if not pyautogui:
            return

        logger.debug(f"Pressing hotkey: {keys}")
        pyautogui.hotkey(*keys)
        time.sleep(self.input_config.action_delay)

    # Shop interactions

    def get_shop_slot_position(self, slot_index: int) -> Tuple[int, int]:
        """Get center position of a shop slot."""
        x = self.regions.shop_x + (slot_index * self.regions.shop_slot_width) + (self.regions.shop_slot_width // 2)
        y = self.regions.shop_y + (self.regions.shop_height // 2)
        return x, y

    def buy_champion(self, slot_index: int):
        """Buy champion from shop slot."""
        x, y = self.get_shop_slot_position(slot_index)
        logger.info(f"Buying champion from slot {slot_index}")
        self.click(x, y)

    def sell_champion(self, slot_index: int):
        """Sell champion from bench."""
        x, y = self.get_bench_slot_position(slot_index)
        logger.info(f"Selling champion from bench slot {slot_index}")

        # Drag to sell area or press E while hovering
        self.click(x, y)  # Select unit
        time.sleep(0.1)
        self.press_key('e')  # Sell hotkey

    def refresh_shop(self):
        """Refresh the shop (costs 2 gold)."""
        logger.info("Refreshing shop")
        self.press_key('d')  # Default refresh hotkey

    def buy_xp(self):
        """Buy XP (costs 4 gold)."""
        logger.info("Buying XP")
        self.press_key('f')  # Default buy XP hotkey

    def toggle_shop_lock(self):
        """Toggle shop lock."""
        x, y = self.regions.lock_button
        logger.info("Toggling shop lock")
        self.click(x, y)

    # Board interactions

    def get_board_hex_position(self, row: int, col: int) -> Tuple[int, int]:
        """Get center position of a board hex."""
        x = self.regions.board_x + (col * self.regions.hex_width) + (self.regions.hex_width // 2)
        y = self.regions.board_y + (row * self.regions.hex_height) + (self.regions.hex_height // 2)

        # Adjust for hex grid offset on odd rows
        if row % 2 == 1:
            x += self.regions.hex_width // 2

        return x, y

    def get_bench_slot_position(self, slot_index: int) -> Tuple[int, int]:
        """Get center position of a bench slot."""
        x = self.regions.bench_x + (slot_index * self.regions.bench_slot_width) + (self.regions.bench_slot_width // 2)
        y = self.regions.bench_y + (self.regions.bench_height // 2)
        return x, y

    def move_unit(self, from_pos: Tuple[int, int], to_pos: Tuple[int, int], from_bench: bool = False):
        """Move a unit from one position to another."""
        if from_bench:
            start = self.get_bench_slot_position(from_pos[1])  # from_pos[1] is slot index
        else:
            start = self.get_board_hex_position(from_pos[0], from_pos[1])

        end = self.get_board_hex_position(to_pos[0], to_pos[1])

        logger.info(f"Moving unit from {from_pos} to {to_pos}")
        self.drag(start, end)

    def place_unit_from_bench(self, bench_slot: int, board_row: int, board_col: int):
        """Place a unit from bench onto the board."""
        start = self.get_bench_slot_position(bench_slot)
        end = self.get_board_hex_position(board_row, board_col)

        logger.info(f"Placing unit from bench slot {bench_slot} to ({board_row}, {board_col})")
        self.drag(start, end)

    def return_unit_to_bench(self, board_row: int, board_col: int, bench_slot: int):
        """Return a unit from board to bench."""
        start = self.get_board_hex_position(board_row, board_col)
        end = self.get_bench_slot_position(bench_slot)

        logger.info(f"Returning unit from ({board_row}, {board_col}) to bench slot {bench_slot}")
        self.drag(start, end)

    # Item interactions

    def get_item_bench_position(self, slot_index: int) -> Tuple[int, int]:
        """Get center position of an item bench slot."""
        row = slot_index // 5
        col = slot_index % 5

        x = self.regions.item_bench_x + (col * self.regions.item_slot_size) + (self.regions.item_slot_size // 2)
        y = self.regions.item_bench_y + (row * self.regions.item_slot_size) + (self.regions.item_slot_size // 2)
        return x, y

    def equip_item(self, item_slot: int, unit_pos: Tuple[int, int], is_bench: bool = False):
        """Equip an item to a unit."""
        start = self.get_item_bench_position(item_slot)

        if is_bench:
            end = self.get_bench_slot_position(unit_pos[1])
        else:
            end = self.get_board_hex_position(unit_pos[0], unit_pos[1])

        logger.info(f"Equipping item {item_slot} to unit at {unit_pos}")
        self.drag(start, end)

    def combine_items(self, item1_slot: int, item2_slot: int, target_pos: Tuple[int, int]):
        """Combine two items and equip to a unit."""
        # Drag first item to unit
        self.equip_item(item1_slot, target_pos)
        time.sleep(0.2)
        # Drag second item to same unit
        self.equip_item(item2_slot, target_pos)

    # Carousel interactions

    def move_to_carousel_champion(self, target_x: int, target_y: int):
        """Move towards a champion on carousel."""
        if not pyautogui:
            return

        # Right-click to move
        logger.info(f"Moving to carousel position ({target_x}, {target_y})")
        self.click(target_x, target_y, right_click=True)

    # Augment interactions

    def select_augment(self, augment_index: int):
        """Select an augment (0, 1, or 2)."""
        # Augment positions (approximate for 1920x1080)
        augment_positions = [
            (460, 540),   # Left augment
            (960, 540),   # Center augment
            (1460, 540),  # Right augment
        ]

        if 0 <= augment_index < 3:
            x, y = augment_positions[augment_index]
            logger.info(f"Selecting augment {augment_index}")
            self.click(x, y)

    # Action execution

    def execute_action(self, action: Action) -> bool:
        """Execute a decision engine action."""
        try:
            if action.action_type == ActionType.BUY_CHAMPION:
                slot_index = action.params.get("slot_index", 0)
                self.buy_champion(slot_index)

            elif action.action_type == ActionType.SELL_CHAMPION:
                slot_index = action.params.get("slot_index", 0)
                self.sell_champion(slot_index)

            elif action.action_type == ActionType.BUY_XP:
                self.buy_xp()

            elif action.action_type == ActionType.REFRESH_SHOP:
                self.refresh_shop()

            elif action.action_type == ActionType.LOCK_SHOP:
                self.toggle_shop_lock()

            elif action.action_type == ActionType.UNLOCK_SHOP:
                self.toggle_shop_lock()

            elif action.action_type == ActionType.MOVE_UNIT:
                from_pos = action.params.get("from_pos", (0, 0))
                to_pos = action.params.get("to_pos", (0, 0))
                self.move_unit(from_pos, to_pos)

            elif action.action_type == ActionType.EQUIP_ITEM:
                item_slot = action.params.get("item_slot", 0)
                target_pos = action.params.get("target_pos", (0, 0))
                self.equip_item(item_slot, target_pos)

            elif action.action_type == ActionType.COMBINE_ITEMS:
                # Would need item slot detection
                pass

            elif action.action_type == ActionType.SELECT_AUGMENT:
                index = action.params.get("index", 0)
                self.select_augment(index)

            elif action.action_type == ActionType.CAROUSEL_PICK:
                # Would need carousel detection
                pass

            elif action.action_type == ActionType.WAIT:
                time.sleep(0.5)

            logger.info(f"Executed action: {action.action_type.value} - {action.reason}")
            return True

        except Exception as e:
            logger.error(f"Failed to execute action {action.action_type}: {e}")
            return False


class CarouselController:
    """Specialized controller for carousel phase."""

    def __init__(self, input_controller: InputController):
        self.input = input_controller
        self.carousel_center = (960, 540)  # Center of screen
        self.carousel_radius = 300  # Approximate carousel radius

    def calculate_champion_position(self, angle: float) -> Tuple[int, int]:
        """Calculate position of champion on carousel."""
        import math
        x = int(self.carousel_center[0] + self.carousel_radius * math.cos(angle))
        y = int(self.carousel_center[1] + self.carousel_radius * math.sin(angle))
        return x, y

    def move_towards_target(self, target_x: int, target_y: int):
        """Move towards target on carousel."""
        self.input.move_to_carousel_champion(target_x, target_y)

    def execute_carousel_strategy(self, priority_items: list, priority_champs: list):
        """Execute carousel picking strategy."""
        # Would need real-time carousel detection
        # For now, move to a strategic position

        # Move to edge where desired items might be
        self.move_towards_target(960, 300)  # Move towards top
        time.sleep(0.5)


class PositioningController:
    """Specialized controller for unit positioning."""

    def __init__(self, input_controller: InputController):
        self.input = input_controller

    def apply_positioning_preset(self, preset: str, board_units: list):
        """Apply a positioning preset."""
        presets = {
            "clump_corner": self._clump_corner_positions,
            "spread": self._spread_positions,
            "front_back": self._front_back_positions,
            "assassin_bait": self._assassin_bait_positions,
        }

        if preset in presets:
            positions = presets[preset](len(board_units))
            # Would reposition all units according to preset
            return positions

        return []

    def _clump_corner_positions(self, unit_count: int) -> list:
        """Clump all units in a corner."""
        positions = [
            (3, 0), (3, 1), (2, 0), (2, 1),
            (3, 2), (2, 2), (1, 0), (1, 1), (1, 2)
        ]
        return positions[:unit_count]

    def _spread_positions(self, unit_count: int) -> list:
        """Spread units across the board."""
        positions = [
            (3, 0), (3, 6), (3, 3),
            (0, 1), (0, 5), (0, 3),
            (2, 2), (2, 4), (1, 3)
        ]
        return positions[:unit_count]

    def _front_back_positions(self, unit_count: int) -> list:
        """Standard front-back positioning."""
        front = [(0, 1), (0, 2), (0, 3), (0, 4), (0, 5)]
        back = [(3, 0), (3, 1), (3, 5), (3, 6)]

        positions = []
        front_count = min(unit_count // 2, len(front))
        back_count = unit_count - front_count

        positions.extend(front[:front_count])
        positions.extend(back[:back_count])

        return positions

    def _assassin_bait_positions(self, unit_count: int) -> list:
        """Position to bait assassins."""
        # Put tank in back corner as bait, carry in opposite corner
        positions = [
            (3, 6),  # Bait unit
            (3, 0), (3, 1),  # Carry corner
            (0, 0), (0, 1), (0, 2),  # Front line
            (2, 0), (2, 1), (1, 0)
        ]
        return positions[:unit_count]
