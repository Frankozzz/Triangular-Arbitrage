#!/usr/bin/env python3
"""
TFT Auto-Play Bot
A script that plays Teamfight Tactics optimally using screen detection and automation.

Usage:
    python tft_main.py [options]

Options:
    --debug         Enable debug mode with extra logging
    --dry-run       Simulate actions without executing them
    --config FILE   Path to custom config file
"""

import argparse
import logging
import signal
import sys
import time
from typing import Optional

from tft_bot.config import BotConfig, EconStrategy, PlayStyle
from tft_bot.game_state import GameStateDetector, GameState, GamePhase, create_mock_game_state
from tft_bot.decision_engine import DecisionEngine, Action, ActionType, StrategyAdvisor
from tft_bot.input_controller import InputController
from tft_bot.utils import setup_logging, create_log_filename, Timer


class TFTBot:
    """Main TFT Bot class."""

    def __init__(self, config: BotConfig, dry_run: bool = False):
        self.config = config
        self.dry_run = dry_run
        self.running = False
        self.paused = False

        # Initialize components
        self.state_detector: Optional[GameStateDetector] = None
        self.decision_engine = DecisionEngine(config)
        self.input_controller = InputController(config)

        # Statistics
        self.actions_taken = 0
        self.games_played = 0
        self.placements = []

        # Logging
        self.logger = logging.getLogger("tft_bot.main")

    def initialize(self):
        """Initialize bot components."""
        self.logger.info("Initializing TFT Bot...")

        try:
            self.state_detector = GameStateDetector(self.config)
            self.state_detector.initialize()
            self.logger.info("Game state detector initialized")
        except Exception as e:
            self.logger.warning(f"Could not initialize screen capture: {e}")
            self.logger.info("Running in simulation mode")
            self.state_detector = None

        self.logger.info("TFT Bot initialized successfully")

    def run(self):
        """Main bot loop."""
        self.running = True
        self.logger.info("Starting TFT Bot main loop")
        self.logger.info("Press Ctrl+C to stop")

        loop_timer = Timer()

        while self.running:
            try:
                loop_timer.start()

                if self.paused:
                    time.sleep(0.5)
                    continue

                # Get current game state
                state = self._get_game_state()

                # Log state summary
                self._log_state_summary(state)

                # Make decisions based on state
                actions = self.decision_engine.evaluate_game_state(state)

                # Execute actions
                for action in actions[:5]:  # Limit actions per cycle
                    self._execute_action(action)

                # Wait before next cycle
                elapsed = loop_timer.stop()
                sleep_time = max(0, self.config.scan_interval - elapsed)
                time.sleep(sleep_time)

            except KeyboardInterrupt:
                self.logger.info("Received interrupt signal")
                self.stop()
            except Exception as e:
                self.logger.error(f"Error in main loop: {e}")
                time.sleep(1)

    def _get_game_state(self) -> GameState:
        """Get current game state."""
        if self.state_detector:
            try:
                return self.state_detector.get_game_state()
            except Exception as e:
                self.logger.warning(f"Error getting game state: {e}")

        # Return mock state for testing/simulation
        return create_mock_game_state()

    def _log_state_summary(self, state: GameState):
        """Log a summary of current game state."""
        self.logger.debug(
            f"Round {state.stage}-{state.round} | "
            f"HP: {state.health} | "
            f"Gold: {state.gold} | "
            f"Level: {state.level} | "
            f"Board: {state.get_board_size()}/{state.level}"
        )

    def _execute_action(self, action: Action):
        """Execute a single action."""
        self.logger.info(f"Action: {action.action_type.value} - {action.reason}")

        if self.dry_run:
            self.logger.debug("(dry run - not executing)")
            return

        success = self.input_controller.execute_action(action)

        if success:
            self.actions_taken += 1
        else:
            self.logger.warning(f"Failed to execute action: {action.action_type}")

    def pause(self):
        """Pause the bot."""
        self.paused = True
        self.logger.info("Bot paused")

    def resume(self):
        """Resume the bot."""
        self.paused = False
        self.logger.info("Bot resumed")

    def stop(self):
        """Stop the bot."""
        self.running = False
        self.logger.info("Bot stopped")
        self._print_statistics()

    def _print_statistics(self):
        """Print bot statistics."""
        self.logger.info("=" * 40)
        self.logger.info("TFT Bot Statistics")
        self.logger.info("=" * 40)
        self.logger.info(f"Actions taken: {self.actions_taken}")
        self.logger.info(f"Games played: {self.games_played}")
        if self.placements:
            avg_placement = sum(self.placements) / len(self.placements)
            self.logger.info(f"Average placement: {avg_placement:.1f}")
        self.logger.info("=" * 40)


def run_demo_mode():
    """Run in demo mode with mock game state."""
    print("\n" + "=" * 60)
    print("TFT Bot - Demo Mode")
    print("=" * 60)

    # Create config and components
    config = BotConfig()
    decision_engine = DecisionEngine(config)
    advisor = StrategyAdvisor()

    # Create mock game state
    state = create_mock_game_state(gold=45, level=6, health=72, stage=3, round=2)

    print(f"\nGame State:")
    print(f"  Round: {state.stage}-{state.round}")
    print(f"  Health: {state.health}")
    print(f"  Gold: {state.gold} (+{state.get_interest()} interest)")
    print(f"  Level: {state.level}")

    print(f"\nShop Champions:")
    for champ in state.shop_champions:
        print(f"  [{champ.slot_index}] {champ.name} ({champ.cost}g)")

    print(f"\nItem Bench: {', '.join(state.item_bench)}")

    # Get decisions
    print("\n" + "-" * 40)
    print("Decision Engine Recommendations:")
    print("-" * 40)

    actions = decision_engine.evaluate_game_state(state)

    for i, action in enumerate(actions[:8], 1):
        print(f"  {i}. [{action.priority}] {action.action_type.value}: {action.reason}")

    # Strategy advice
    print("\n" + "-" * 40)
    print("Strategic Advice:")
    print("-" * 40)

    level_advice = advisor.get_level_advice(state)
    print(f"  Leveling: {level_advice}")

    roll_advice = advisor.get_roll_advice(state, config)
    print(f"  Economy: {roll_advice}")

    shop_advice = advisor.get_shop_advice(state.shop_champions, state)
    for advice in shop_advice:
        print(f"  Shop: {advice}")

    print("\n" + "=" * 60)
    print("Demo complete. Run with --live to start actual bot.")
    print("=" * 60 + "\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="TFT Auto-Play Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python tft_main.py --demo           Run demo with mock game state
    python tft_main.py --live           Run bot with live game
    python tft_main.py --live --debug   Run with debug logging
    python tft_main.py --dry-run        Simulate without executing actions
        """
    )

    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run in demo mode with mock game state"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run bot with live game detection"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate actions without executing"
    )
    parser.add_argument(
        "--strategy",
        choices=["standard", "aggressive", "greedy"],
        default="standard",
        help="Economy strategy to use"
    )
    parser.add_argument(
        "--playstyle",
        choices=["standard", "fast_8", "slow_roll", "hyper_roll"],
        default="standard",
        help="Play style to use"
    )

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.debug else logging.INFO
    log_file = create_log_filename() if args.live else None
    setup_logging(level=log_level, log_file=log_file)

    logger = logging.getLogger("tft_bot.main")

    # Demo mode
    if args.demo or (not args.live):
        run_demo_mode()
        return

    # Create configuration
    config = BotConfig()

    # Apply strategy settings
    strategy_map = {
        "standard": EconStrategy.STANDARD,
        "aggressive": EconStrategy.AGGRESSIVE,
        "greedy": EconStrategy.GREEDY,
    }
    config.econ_strategy = strategy_map.get(args.strategy, EconStrategy.STANDARD)

    playstyle_map = {
        "standard": PlayStyle.STANDARD,
        "fast_8": PlayStyle.FAST_8,
        "slow_roll": PlayStyle.SLOW_ROLL,
        "hyper_roll": PlayStyle.HYPER_ROLL,
    }
    config.play_style = playstyle_map.get(args.playstyle, PlayStyle.STANDARD)

    config.debug_mode = args.debug

    logger.info(f"Strategy: {config.econ_strategy.value}")
    logger.info(f"Play style: {config.play_style.value}")

    # Create and run bot
    bot = TFTBot(config, dry_run=args.dry_run)

    # Setup signal handlers
    def signal_handler(sig, frame):
        logger.info("Interrupt received, shutting down...")
        bot.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Initialize and run
    bot.initialize()
    bot.run()


if __name__ == "__main__":
    main()
