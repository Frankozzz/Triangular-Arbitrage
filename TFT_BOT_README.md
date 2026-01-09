# TFT Auto-Play Bot

An automated bot that plays Teamfight Tactics (TFT) optimally using screen detection and decision-making algorithms.

## Features

- **Optimal Decision Making**: Makes economically sound decisions based on current game state
- **Champion Tier Lists**: Built-in tier rankings for all champions
- **Meta Compositions**: Tracks and plays toward meta team compositions
- **Smart Economy Management**: Knows when to level, roll, and save gold
- **Item Management**: Prioritizes best items for carry champions
- **Positioning Logic**: Positions units optimally (tanks front, carries back)
- **Multiple Strategies**: Supports different play styles (Fast 8, Slow Roll, Standard)

## Installation

### Prerequisites

1. Python 3.10 or higher
2. Tesseract OCR installed on your system
   - Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki
   - Linux: `sudo apt install tesseract-ocr`
   - macOS: `brew install tesseract`

### Install Dependencies

```bash
pip install -r tft_requirements.txt
```

## Usage

### Demo Mode (No Game Required)

Run the bot in demo mode to see how decisions are made:

```bash
python tft_main.py --demo
```

### Live Mode

Run the bot with an actual TFT game:

```bash
python tft_main.py --live
```

### Command Line Options

```
Options:
    --demo          Run in demo mode with mock game state
    --live          Run bot with live game detection
    --debug         Enable debug logging
    --dry-run       Simulate actions without executing
    --strategy      Economy strategy: standard, aggressive, greedy
    --playstyle     Play style: standard, fast_8, slow_roll, hyper_roll
```

### Examples

```bash
# Demo mode
python tft_main.py --demo

# Live with debug logging
python tft_main.py --live --debug

# Fast 8 strategy
python tft_main.py --live --playstyle fast_8

# Aggressive rolling
python tft_main.py --live --strategy aggressive

# Test without executing actions
python tft_main.py --live --dry-run
```

## Architecture

```
tft_bot/
├── __init__.py          # Package initialization
├── config.py            # Configuration settings
├── champion_data.py     # Champion database and tier lists
├── item_data.py         # Item recipes and priorities
├── game_state.py        # Screen capture and state detection
├── decision_engine.py   # Decision making logic
├── input_controller.py  # Mouse/keyboard automation
└── utils.py            # Utility functions

tft_main.py              # Main entry point
tft_requirements.txt     # Python dependencies
```

## Decision Engine

The bot makes decisions based on:

### Economy
- **Interest Tracking**: Maintains gold breakpoints (10, 20, 30, 40, 50)
- **Level Timing**: Follows optimal leveling curves
- **Roll Timing**: Knows when to roll vs. save

### Champion Evaluation
- **Tier Rating**: Uses S/A/B/C/D tier ratings
- **Pair Priority**: Prioritizes completing 2-stars and 3-stars
- **Synergy Bonus**: Values champions that complete trait breakpoints
- **Carry Focus**: Identifies and prioritizes carry units

### Composition
- **Meta Tracking**: Built-in meta compositions
- **Flexible Play**: Adapts based on what units are offered
- **Contested Awareness**: Can avoid heavily contested comps

## Strategies

### Standard (Default)
- Balanced approach
- Level on standard timings
- Roll when above 50 gold

### Fast 8
- Rush to level 8
- Minimize rolling early
- Power spike at level 8

### Slow Roll
- Stay at level 5-6
- Roll above 50 gold for 3-stars
- Strong early-mid game

### Hyper Roll
- Early aggression
- Roll at level 5
- 3-star low-cost units

## Screen Resolution

The bot is calibrated for 1920x1080 resolution. Other resolutions may require adjusting coordinates in `config.py`.

## Limitations

- Requires TFT to be running in borderless/windowed mode
- Screen detection accuracy depends on visual clarity
- Champion recognition requires template images (not included)
- OCR accuracy may vary based on screen settings

## Disclaimer

This bot is for educational purposes only. Using automation tools may violate Riot Games' Terms of Service. Use at your own risk.

## Contributing

Feel free to contribute by:
- Adding champion templates for better detection
- Improving decision algorithms
- Adding support for different resolutions
- Updating champion/item data for new sets

## License

MIT License - See LICENSE file for details.
