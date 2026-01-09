"""
Decision engine for TFT Bot.
Determines optimal actions based on current game state.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Set
from enum import Enum

from .config import BotConfig, EconStrategy, PlayStyle, ROLL_ODDS
from .game_state import GameState, GamePhase, ShopChampion, BoardUnit, BenchUnit
from .champion_data import (
    Champion, CHAMPIONS, Trait, TRAIT_THRESHOLDS,
    META_COMPS, get_tier_list, get_carries, CHAMPION_POOL_SIZE
)
from .item_data import (
    get_craftable_items, get_best_item_for_champion,
    COMPLETED_ITEMS, COMPONENTS, get_item_recipe
)


logger = logging.getLogger(__name__)


class ActionType(Enum):
    """Types of actions the bot can take."""
    BUY_CHAMPION = "buy_champion"
    SELL_CHAMPION = "sell_champion"
    BUY_XP = "buy_xp"
    REFRESH_SHOP = "refresh_shop"
    LOCK_SHOP = "lock_shop"
    UNLOCK_SHOP = "unlock_shop"
    MOVE_UNIT = "move_unit"
    EQUIP_ITEM = "equip_item"
    COMBINE_ITEMS = "combine_items"
    SELECT_AUGMENT = "select_augment"
    CAROUSEL_PICK = "carousel_pick"
    WAIT = "wait"


@dataclass
class Action:
    """An action to be performed."""
    action_type: ActionType
    priority: int = 0
    params: Dict = field(default_factory=dict)
    reason: str = ""


@dataclass
class CompositionTracker:
    """Tracks current composition and target composition."""
    target_comp: Optional[str] = None
    core_units: Set[str] = field(default_factory=set)
    flex_units: Set[str] = field(default_factory=set)
    main_carry: Optional[str] = None
    owned_core_units: Set[str] = field(default_factory=set)

    def set_target(self, comp_name: str):
        """Set target composition."""
        if comp_name in META_COMPS:
            comp = META_COMPS[comp_name]
            self.target_comp = comp_name
            self.core_units = set(comp["core_units"])
            self.flex_units = set(comp["flex_units"])
            self.main_carry = comp["main_carry"]


class DecisionEngine:
    """Makes optimal decisions based on game state."""

    def __init__(self, config: BotConfig):
        self.config = config
        self.comp_tracker = CompositionTracker()
        self.action_queue: List[Action] = []

        # Track what we've bought this round
        self.bought_this_round: Set[str] = set()

        # Contested tracking (what opponents are playing)
        self.contested_comps: Set[str] = set()

    def evaluate_game_state(self, state: GameState) -> List[Action]:
        """
        Evaluate game state and return list of optimal actions.
        Actions are sorted by priority (highest first).
        """
        self.action_queue = []

        # Phase-specific decisions
        if state.phase == GamePhase.PLANNING:
            self._evaluate_planning_phase(state)
        elif state.phase == GamePhase.CAROUSEL:
            self._evaluate_carousel(state)
        elif state.phase == GamePhase.AUGMENT_SELECTION:
            self._evaluate_augments(state)
        elif state.phase == GamePhase.ITEM_SELECTION:
            self._evaluate_item_selection(state)

        # Sort by priority
        self.action_queue.sort(key=lambda x: -x.priority)

        return self.action_queue

    def _evaluate_planning_phase(self, state: GameState):
        """Evaluate actions during planning phase."""

        # 1. Evaluate economy decisions (level up, roll, save gold)
        self._evaluate_economy(state)

        # 2. Evaluate shop purchases
        self._evaluate_shop(state)

        # 3. Evaluate positioning
        self._evaluate_positioning(state)

        # 4. Evaluate items
        self._evaluate_items(state)

        # 5. Evaluate sells
        self._evaluate_sells(state)

    def _evaluate_economy(self, state: GameState):
        """Evaluate economy decisions."""
        gold = state.gold
        level = state.level
        health = state.health
        round_num = state.round_number

        # Emergency mode - low HP
        if health <= self.config.hp_panic_threshold:
            logger.info("PANIC MODE: Health critical, rolling down")
            self._add_roll_down_actions(state)
            return

        # Check if we should level
        should_level = self._should_level_up(state)

        # Standard leveling
        if should_level and state.can_level_up():
            # Calculate how many times to buy XP
            xp_buys = self._calculate_xp_buys(state)
            for _ in range(xp_buys):
                self._add_action(Action(
                    action_type=ActionType.BUY_XP,
                    priority=90,
                    reason=f"Level up to {level + 1} on round {state.stage}-{state.round}"
                ))

        # Check if we should roll
        should_roll = self._should_roll(state)

        if should_roll and state.can_refresh():
            # Standard rolling - maintain interest
            if gold > self.config.min_gold_to_roll:
                rolls = (gold - self.config.min_gold_to_roll) // 2
                rolls = min(rolls, 5)  # Cap at 5 rolls
                for _ in range(rolls):
                    self._add_action(Action(
                        action_type=ActionType.REFRESH_SHOP,
                        priority=70,
                        reason="Rolling for upgrades while maintaining interest"
                    ))

    def _should_level_up(self, state: GameState) -> bool:
        """Determine if we should level up."""
        level = state.level
        round_num = state.round_number
        gold = state.gold

        # Check timing thresholds
        for target_level, target_round in self.config.level_timing.items():
            if level < target_level and round_num >= target_round:
                return True

        # Fast 8 strategy
        if self.config.play_style == PlayStyle.FAST_8:
            if level < 8 and gold >= 4:
                return True

        # Check if we should level to field more units
        board_size = state.get_board_size()
        if board_size >= level and level < 10:
            return True

        return False

    def _calculate_xp_buys(self, state: GameState) -> int:
        """Calculate optimal number of XP purchases."""
        gold = state.gold
        level = state.level

        # Conservative: buy to maintain interest
        max_spend = gold - 10  # Keep at least 10 gold for interest

        if max_spend < 4:
            return 0

        # How many XP can we buy while maintaining 10 gold?
        xp_buys = max_spend // 4

        # Cap based on level
        return min(xp_buys, 3)

    def _should_roll(self, state: GameState) -> bool:
        """Determine if we should roll."""
        gold = state.gold
        level = state.level
        health = state.health
        round_num = state.round_number

        # Low HP roll
        if health <= self.config.hp_caution_threshold:
            return True

        # Roll down timing
        for roll_level, roll_round in self.config.roll_down_levels.items():
            if level == roll_level and round_num >= roll_round:
                return True

        # Slow roll strategy at lower levels
        if self.config.play_style == PlayStyle.SLOW_ROLL:
            if level in [5, 6] and gold > 50:
                return True

        # Roll if we have pairs to upgrade
        if self._has_priority_pairs(state):
            return gold > 30

        return False

    def _has_priority_pairs(self, state: GameState) -> bool:
        """Check if we have important pairs to upgrade."""
        for unit in state.board_units + state.bench_units:
            if state.has_pair(unit.champion.name):
                if unit.champion.is_carry or unit.champion.tier_rating >= 4.0:
                    return True
        return False

    def _add_roll_down_actions(self, state: GameState):
        """Add actions for rolling down all gold."""
        gold = state.gold

        # Level first if we can
        while gold >= 4 and state.level < 8:
            self._add_action(Action(
                action_type=ActionType.BUY_XP,
                priority=100,
                reason="Level before roll down"
            ))
            gold -= 4

        # Then roll
        rolls = gold // 2
        for _ in range(rolls):
            self._add_action(Action(
                action_type=ActionType.REFRESH_SHOP,
                priority=95,
                reason="Roll down for board strength"
            ))

    def _evaluate_shop(self, state: GameState):
        """Evaluate shop purchases."""
        gold = state.gold

        for shop_champ in state.shop_champions:
            score = self._score_shop_champion(shop_champ, state)

            if score > 0 and gold >= shop_champ.cost:
                # Check bench space
                if state.get_bench_size() < self.config.max_bench_size:
                    self._add_action(Action(
                        action_type=ActionType.BUY_CHAMPION,
                        priority=score,
                        params={"slot_index": shop_champ.slot_index, "name": shop_champ.name},
                        reason=f"Buy {shop_champ.name} (score: {score})"
                    ))
                elif self._can_sell_for_upgrade(shop_champ, state):
                    # Can sell something to make room
                    self._add_action(Action(
                        action_type=ActionType.BUY_CHAMPION,
                        priority=score - 10,
                        params={"slot_index": shop_champ.slot_index, "name": shop_champ.name},
                        reason=f"Buy {shop_champ.name} (will sell to make room)"
                    ))

    def _score_shop_champion(self, shop_champ: ShopChampion, state: GameState) -> int:
        """Score a shop champion for purchase decision."""
        score = 0
        champ_name = shop_champ.name

        if champ_name not in CHAMPIONS:
            return 0

        champion = CHAMPIONS[champ_name]

        # Base score from tier rating
        score += int(champion.tier_rating * 10)

        # Bonus for pairs (completing a 2-star)
        current_count = state.get_unit_count(champ_name)
        if current_count == 2:  # Will make 3-star
            score += 100
        elif current_count == 1:  # Will make pair
            score += 50
        elif current_count == 5:  # Will complete 2-star (3+2)
            score += 80
        elif current_count == 8:  # Will make 3-star (3+3+2)
            score += 150

        # Bonus for carries
        if champion.is_carry:
            score += 30

        # Bonus for target comp units
        if self.comp_tracker.target_comp:
            if champ_name in self.comp_tracker.core_units:
                score += 40
            elif champ_name in self.comp_tracker.flex_units:
                score += 20

        # Bonus for active synergies
        for trait in champion.traits:
            if trait in state.active_traits:
                current = state.active_traits[trait]
                thresholds = TRAIT_THRESHOLDS.get(trait, [])
                for threshold in thresholds:
                    if current == threshold - 1:
                        score += 25  # About to hit a breakpoint
                        break

        # Cost efficiency check
        if state.gold < 20 and shop_champ.cost > 3:
            score -= 30  # Penalize expensive purchases when low on gold

        # Early game: prefer low cost
        if state.round_number < 10 and shop_champ.cost <= 2:
            score += 10

        # Late game: prefer high cost
        if state.round_number > 20 and shop_champ.cost >= 4:
            score += 15

        return score

    def _can_sell_for_upgrade(self, shop_champ: ShopChampion, state: GameState) -> bool:
        """Check if we can sell a unit to make room for an upgrade."""
        # Check if buying this would complete a 2-star
        count = state.get_unit_count(shop_champ.name)
        return count in [2, 5, 8]  # Would complete an upgrade

    def _evaluate_positioning(self, state: GameState):
        """Evaluate unit positioning on the board."""
        board_units = state.board_units

        if not board_units:
            return

        # Identify carries and tanks
        carries = [u for u in board_units if u.champion.is_carry]
        tanks = [u for u in board_units if Trait.VANGUARD in u.champion.traits or
                 Trait.BASTION in u.champion.traits]

        # Basic positioning logic:
        # - Tanks in front row
        # - Carries in back row, corners often safest

        for unit in tanks:
            # Should be in front row (row 0 or 1)
            if unit.position[0] > 1:
                self._add_action(Action(
                    action_type=ActionType.MOVE_UNIT,
                    priority=40,
                    params={
                        "from_pos": unit.position,
                        "to_pos": (0, unit.position[1])
                    },
                    reason=f"Move tank {unit.champion.name} to front line"
                ))

        for unit in carries:
            # Should be in back row (row 3)
            if unit.position[0] < 3:
                # Prefer corners for safety
                target_col = 0 if unit.position[1] < 3 else 6
                self._add_action(Action(
                    action_type=ActionType.MOVE_UNIT,
                    priority=45,
                    params={
                        "from_pos": unit.position,
                        "to_pos": (3, target_col)
                    },
                    reason=f"Move carry {unit.champion.name} to back corner"
                ))

    def _evaluate_items(self, state: GameState):
        """Evaluate item combinations and equipment."""
        item_bench = state.item_bench

        # Check what items we can craft
        craftable = get_craftable_items(item_bench)

        # Find best carry to equip items
        carry_unit = self._find_best_carry(state)

        if carry_unit and craftable:
            # Determine if carry is AD or AP
            if any(trait in [Trait.HUNTER, Trait.MULTISTRIKER, Trait.WARRIOR]
                   for trait in carry_unit.champion.traits):
                carry_type = "ad_carry"
            else:
                carry_type = "ap_carry"

            best_item = get_best_item_for_champion(carry_type, craftable)

            if best_item:
                recipe = get_item_recipe(best_item)
                if recipe:
                    self._add_action(Action(
                        action_type=ActionType.COMBINE_ITEMS,
                        priority=60,
                        params={
                            "item1": recipe[0],
                            "item2": recipe[1],
                            "target_unit": carry_unit.position
                        },
                        reason=f"Craft {best_item} for {carry_unit.champion.name}"
                    ))

        # Slam items early if configured
        if self.config.slam_items_early and state.round_number < 12:
            if len(item_bench) >= 4:  # Too many components, just slam
                if craftable:
                    self._add_action(Action(
                        action_type=ActionType.COMBINE_ITEMS,
                        priority=55,
                        params={"item": craftable[0]},
                        reason="Slam items early to not waste"
                    ))

    def _find_best_carry(self, state: GameState) -> Optional[BoardUnit]:
        """Find the best carry unit on board."""
        board_units = state.board_units

        # Sort by: is_carry, tier_rating, star_level
        carries = sorted(
            [u for u in board_units if u.champion.is_carry],
            key=lambda x: (-x.star_level, -x.champion.tier_rating)
        )

        if carries:
            return carries[0]

        # If no dedicated carry, pick highest tier unit
        if board_units:
            return sorted(board_units, key=lambda x: (-x.star_level, -x.champion.tier_rating))[0]

        return None

    def _evaluate_sells(self, state: GameState):
        """Evaluate which units to sell."""
        bench_units = state.bench_units

        # If bench is full, might need to sell something
        if state.get_bench_size() >= self.config.max_bench_size:
            # Find lowest value unit to sell
            worst_unit = min(
                bench_units,
                key=lambda u: self._unit_value(u, state)
            )

            if self._unit_value(worst_unit, state) < 20:
                self._add_action(Action(
                    action_type=ActionType.SELL_CHAMPION,
                    priority=30,
                    params={"slot_index": worst_unit.slot_index},
                    reason=f"Sell {worst_unit.champion.name} to make bench space"
                ))

    def _unit_value(self, unit: BenchUnit, state: GameState) -> int:
        """Calculate value of a unit for sell evaluation."""
        value = 0

        # Base value from cost and stars
        value += unit.champion.cost * 10 * unit.star_level

        # Value from tier rating
        value += int(unit.champion.tier_rating * 5)

        # Value from pairs
        count = state.get_unit_count(unit.champion.name)
        if count >= 2:
            value += 30

        # Value from target comp
        if unit.champion.name in self.comp_tracker.core_units:
            value += 50

        # Value from being a carry
        if unit.champion.is_carry:
            value += 20

        return value

    def _evaluate_carousel(self, state: GameState):
        """Evaluate carousel picks."""
        # Priority: items we need > upgrade units > high cost units
        # This would need carousel detection to implement fully

        self._add_action(Action(
            action_type=ActionType.CAROUSEL_PICK,
            priority=100,
            params={"strategy": "best_item"},
            reason="Pick carousel champion with best item"
        ))

    def _evaluate_augments(self, state: GameState):
        """Evaluate augment selection."""
        # Would need augment detection and tier list
        # For now, placeholder action

        self._add_action(Action(
            action_type=ActionType.SELECT_AUGMENT,
            priority=100,
            params={"index": 0},  # Would pick best augment
            reason="Select best augment"
        ))

    def _evaluate_item_selection(self, state: GameState):
        """Evaluate item selection (from armory)."""
        # Would need item detection
        self._add_action(Action(
            action_type=ActionType.WAIT,
            priority=50,
            reason="Waiting for item selection"
        ))

    def _add_action(self, action: Action):
        """Add action to queue."""
        self.action_queue.append(action)

    def select_composition(self, state: GameState) -> str:
        """Select best composition based on early game units."""
        # Score each meta comp based on what we have
        comp_scores: Dict[str, int] = {}

        for comp_name, comp in META_COMPS.items():
            if comp_name in self.contested_comps:
                continue

            score = 0
            core_units = comp["core_units"]

            # Check what units we already have
            for unit in state.board_units + state.bench_units:
                if unit.champion.name in core_units:
                    score += 20 * unit.star_level
                elif unit.champion.name in comp["flex_units"]:
                    score += 10 * unit.star_level

            # Check shop for comp units
            for shop_champ in state.shop_champions:
                if shop_champ.name in core_units:
                    score += 5

            # Bonus for S-tier comps
            if comp["tier"] == "S":
                score += 15
            elif comp["tier"] == "A":
                score += 10

            comp_scores[comp_name] = score

        # Select highest scoring comp
        if comp_scores:
            best_comp = max(comp_scores.items(), key=lambda x: x[1])
            if best_comp[1] > 20:  # Minimum threshold
                self.comp_tracker.set_target(best_comp[0])
                logger.info(f"Selected composition: {best_comp[0]} (score: {best_comp[1]})")
                return best_comp[0]

        return ""

    def get_next_action(self, state: GameState) -> Optional[Action]:
        """Get the single best action to take."""
        actions = self.evaluate_game_state(state)
        return actions[0] if actions else None


class StrategyAdvisor:
    """Provides strategic advice based on game state."""

    @staticmethod
    def get_level_advice(state: GameState) -> str:
        """Get advice on leveling."""
        level = state.level
        gold = state.gold
        round_num = state.round_number

        if level < 4 and round_num >= 5:
            return "Level to 4 ASAP for carousel"
        elif level < 5 and round_num >= 9:
            return "Level to 5 to hit 3-costs"
        elif level < 6 and round_num >= 13:
            return "Level to 6 for more unit capacity"
        elif level < 7 and round_num >= 18:
            return "Level to 7 to hit 4-costs"
        elif level < 8 and round_num >= 24:
            return "Level to 8 for 4-cost odds"

        return "Maintain economy and wait for level timing"

    @staticmethod
    def get_roll_advice(state: GameState, config: BotConfig) -> str:
        """Get advice on rolling."""
        gold = state.gold
        level = state.level
        health = state.health

        if health < 30:
            return "ROLL NOW - Critical HP, need to stabilize"
        elif health < 50:
            return "Consider rolling - HP is getting low"
        elif gold > 50:
            return f"Can roll down to 50 gold while maintaining max interest"

        interest = min(gold // 10, 5)
        return f"Current interest: {interest}g - Maintain {interest * 10}g minimum"

    @staticmethod
    def get_shop_advice(shop: List[ShopChampion], state: GameState) -> List[str]:
        """Get advice on shop purchases."""
        advice = []

        for champ in shop:
            if champ.name not in CHAMPIONS:
                continue

            champion = CHAMPIONS[champ.name]
            count = state.get_unit_count(champ.name)

            if count == 2:
                advice.append(f"BUY {champ.name} - Will complete 2-star!")
            elif count == 1 and champion.is_carry:
                advice.append(f"Consider {champ.name} - Pair for carry unit")
            elif champion.tier_rating >= 4.5:
                advice.append(f"Strong unit: {champ.name} ({champion.tier_rating}/5)")

        return advice
