"""
Item data including components, completed items, and item priority rankings.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from enum import Enum


class ItemType(Enum):
    """Item classification types."""
    COMPONENT = "component"
    COMPLETED = "completed"
    RADIANT = "radiant"
    ARTIFACT = "artifact"
    SUPPORT = "support"
    EMBLEM = "emblem"


class ItemCategory(Enum):
    """Item category for prioritization."""
    CARRY_AD = "carry_ad"       # AD carry items
    CARRY_AP = "carry_ap"       # AP carry items
    TANK = "tank"               # Tank items
    UTILITY = "utility"         # Utility items
    SUPPORT_ITEM = "support"    # Support items


@dataclass
class Item:
    """Item data structure."""
    name: str
    item_type: ItemType
    category: ItemCategory
    components: Tuple[str, str] = ("", "")  # For completed items
    tier_rating: float = 3.0  # S=5, A=4, B=3, C=2, D=1
    description: str = ""


# Component items
COMPONENTS = {
    "BFSword": Item(
        name="BFSword",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.CARRY_AD,
        tier_rating=4.5,
        description="+10 Attack Damage"
    ),
    "RecurveBow": Item(
        name="RecurveBow",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.CARRY_AD,
        tier_rating=4.5,
        description="+10% Attack Speed"
    ),
    "NeedlesslyLargeRod": Item(
        name="NeedlesslyLargeRod",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.CARRY_AP,
        tier_rating=4.0,
        description="+10 Ability Power"
    ),
    "TearOfTheGoddess": Item(
        name="TearOfTheGoddess",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.CARRY_AP,
        tier_rating=3.5,
        description="+15 Mana"
    ),
    "ChainVest": Item(
        name="ChainVest",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.TANK,
        tier_rating=3.5,
        description="+20 Armor"
    ),
    "NegatronCloak": Item(
        name="NegatronCloak",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.TANK,
        tier_rating=3.5,
        description="+20 Magic Resist"
    ),
    "GiantsBelt": Item(
        name="GiantsBelt",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.TANK,
        tier_rating=4.0,
        description="+150 Health"
    ),
    "SparringGloves": Item(
        name="SparringGloves",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.CARRY_AD,
        tier_rating=4.0,
        description="+10% Crit Chance"
    ),
    "Spatula": Item(
        name="Spatula",
        item_type=ItemType.COMPONENT,
        category=ItemCategory.UTILITY,
        tier_rating=5.0,
        description="Special item component"
    ),
}

# Completed items
COMPLETED_ITEMS = {
    # AD Carry Items
    "Deathblade": Item(
        name="Deathblade",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("BFSword", "BFSword"),
        tier_rating=4.0,
        description="+55 Attack Damage"
    ),
    "GiantSlayer": Item(
        name="GiantSlayer",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("BFSword", "RecurveBow"),
        tier_rating=4.5,
        description="Deal 25% more damage to enemies with more max HP"
    ),
    "GuinsoosRageblade": Item(
        name="GuinsoosRageblade",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("RecurveBow", "NeedlesslyLargeRod"),
        tier_rating=5.0,
        description="Attacks grant stacking Attack Speed"
    ),
    "Bloodthirster": Item(
        name="Bloodthirster",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("BFSword", "NegatronCloak"),
        tier_rating=4.5,
        description="Omnivamp and shield when low HP"
    ),
    "InfinityEdge": Item(
        name="InfinityEdge",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("BFSword", "SparringGloves"),
        tier_rating=4.5,
        description="+35% Crit Damage"
    ),
    "LastWhisper": Item(
        name="LastWhisper",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("RecurveBow", "SparringGloves"),
        tier_rating=4.0,
        description="Attacks shred armor"
    ),
    "TitansResolve": Item(
        name="TitansResolve",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("RecurveBow", "ChainVest"),
        tier_rating=5.0,
        description="Stacking Attack Damage and Armor"
    ),
    "RunaansHurricane": Item(
        name="RunaansHurricane",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("RecurveBow", "NegatronCloak"),
        tier_rating=4.0,
        description="Attacks fire bolts at nearby enemies"
    ),
    "StatikkShiv": Item(
        name="StatikkShiv",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("RecurveBow", "TearOfTheGoddess"),
        tier_rating=3.5,
        description="Magic damage chain lightning"
    ),
    "RedBuff": Item(
        name="RedBuff",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("RecurveBow", "GiantsBelt"),
        tier_rating=3.5,
        description="Attacks burn and reduce healing"
    ),
    "HandOfJustice": Item(
        name="HandOfJustice",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AD,
        components=("TearOfTheGoddess", "SparringGloves"),
        tier_rating=4.5,
        description="Random damage or lifesteal boost"
    ),

    # AP Carry Items
    "JeweledGauntlet": Item(
        name="JeweledGauntlet",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("NeedlesslyLargeRod", "SparringGloves"),
        tier_rating=5.0,
        description="Abilities can crit"
    ),
    "RabadonsDeathcap": Item(
        name="RabadonsDeathcap",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("NeedlesslyLargeRod", "NeedlesslyLargeRod"),
        tier_rating=4.0,
        description="+50 Ability Power"
    ),
    "HextechGunblade": Item(
        name="HextechGunblade",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("BFSword", "NeedlesslyLargeRod"),
        tier_rating=4.0,
        description="Heal for damage dealt"
    ),
    "BlueBuff": Item(
        name="BlueBuff",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("TearOfTheGoddess", "TearOfTheGoddess"),
        tier_rating=5.0,
        description="Gain mana after casting"
    ),
    "SpearOfShojin": Item(
        name="SpearOfShojin",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("BFSword", "TearOfTheGoddess"),
        tier_rating=4.5,
        description="Attacks restore mana"
    ),
    "ArchangelsStaff": Item(
        name="ArchangelsStaff",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("NeedlesslyLargeRod", "TearOfTheGoddess"),
        tier_rating=3.5,
        description="Gain AP over time"
    ),
    "Morellonomicon": Item(
        name="Morellonomicon",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("NeedlesslyLargeRod", "GiantsBelt"),
        tier_rating=4.0,
        description="Abilities burn and reduce healing"
    ),
    "IonicSpark": Item(
        name="IonicSpark",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.CARRY_AP,
        components=("NeedlesslyLargeRod", "NegatronCloak"),
        tier_rating=3.5,
        description="Shred MR on enemies"
    ),

    # Tank Items
    "Warmogs": Item(
        name="Warmogs",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.TANK,
        components=("GiantsBelt", "GiantsBelt"),
        tier_rating=5.0,
        description="+1000 Health, regen HP"
    ),
    "SunfireCape": Item(
        name="SunfireCape",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.TANK,
        components=("ChainVest", "GiantsBelt"),
        tier_rating=4.0,
        description="Burn adjacent enemies"
    ),
    "Gargoyle": Item(
        name="Gargoyle",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.TANK,
        components=("ChainVest", "NegatronCloak"),
        tier_rating=4.5,
        description="Gain AR/MR per enemy targeting"
    ),
    "DragonsClaw": Item(
        name="DragonsClaw",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.TANK,
        components=("NegatronCloak", "NegatronCloak"),
        tier_rating=4.5,
        description="+120 Magic Resist"
    ),
    "BrambleVest": Item(
        name="BrambleVest",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.TANK,
        components=("ChainVest", "ChainVest"),
        tier_rating=4.0,
        description="Reflect damage when hit"
    ),
    "SteadfastHeart": Item(
        name="SteadfastHeart",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.TANK,
        components=("SparringGloves", "GiantsBelt"),
        tier_rating=3.5,
        description="Gain Armor and MR when not moving"
    ),

    # Utility Items
    "Redemption": Item(
        name="Redemption",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.UTILITY,
        components=("TearOfTheGoddess", "GiantsBelt"),
        tier_rating=4.0,
        description="Heal allies in area"
    ),
    "Zephyr": Item(
        name="Zephyr",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.UTILITY,
        components=("GiantsBelt", "NegatronCloak"),
        tier_rating=4.0,
        description="Banish an enemy at start"
    ),
    "Shroud": Item(
        name="Shroud",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.UTILITY,
        components=("ChainVest", "SparringGloves"),
        tier_rating=3.5,
        description="Increase max mana of enemies"
    ),
    "EdgeOfNight": Item(
        name="EdgeOfNight",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.UTILITY,
        components=("BFSword", "ChainVest"),
        tier_rating=3.5,
        description="Stealth and damage reduction on low HP"
    ),
    "ThiefsGloves": Item(
        name="ThiefsGloves",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.UTILITY,
        components=("SparringGloves", "SparringGloves"),
        tier_rating=4.5,
        description="Equip random items each round"
    ),
    "TacticiansCrown": Item(
        name="TacticiansCrown",
        item_type=ItemType.COMPLETED,
        category=ItemCategory.UTILITY,
        components=("Spatula", "Spatula"),
        tier_rating=5.0,
        description="+1 team size"
    ),
}


# All items combined
ALL_ITEMS = {**COMPONENTS, **COMPLETED_ITEMS}


def get_item_recipe(item_name: str) -> Optional[Tuple[str, str]]:
    """Get the components needed to make an item."""
    if item_name in COMPLETED_ITEMS:
        return COMPLETED_ITEMS[item_name].components
    return None


def get_craftable_items(components: List[str]) -> List[str]:
    """Get list of items that can be crafted from available components."""
    craftable = []
    component_count = {}

    for comp in components:
        component_count[comp] = component_count.get(comp, 0) + 1

    for item_name, item in COMPLETED_ITEMS.items():
        c1, c2 = item.components
        if c1 == "" or c2 == "":
            continue

        temp_count = component_count.copy()
        can_craft = True

        if c1 in temp_count and temp_count[c1] > 0:
            temp_count[c1] -= 1
        else:
            can_craft = False

        if can_craft:
            if c2 in temp_count and temp_count[c2] > 0:
                pass
            else:
                can_craft = False

        if can_craft:
            craftable.append(item_name)

    return craftable


def get_best_item_for_champion(champion_type: str, available_items: List[str]) -> Optional[str]:
    """Get the best item from available items for a champion type."""
    if champion_type == "ad_carry":
        priority = ["GuinsoosRageblade", "TitansResolve", "GiantSlayer",
                    "Bloodthirster", "HandOfJustice", "InfinityEdge", "LastWhisper"]
    elif champion_type == "ap_carry":
        priority = ["JeweledGauntlet", "BlueBuff", "SpearOfShojin",
                    "RabadonsDeathcap", "Morellonomicon", "HextechGunblade"]
    elif champion_type == "tank":
        priority = ["Warmogs", "Gargoyle", "DragonsClaw",
                    "BrambleVest", "SunfireCape", "Redemption"]
    else:
        priority = list(COMPLETED_ITEMS.keys())

    for item in priority:
        if item in available_items:
            return item

    return available_items[0] if available_items else None


# Item priority for carousel and drops
ITEM_PRIORITY = {
    # S-tier components
    "BFSword": 5,
    "RecurveBow": 5,
    "NeedlesslyLargeRod": 4,
    "SparringGloves": 4,
    "GiantsBelt": 4,
    "TearOfTheGoddess": 4,
    "ChainVest": 3,
    "NegatronCloak": 3,
    "Spatula": 5,
}


def get_carousel_priority(needed_items: List[str]) -> Dict[str, int]:
    """Get prioritized list for carousel based on what items are needed."""
    priority = ITEM_PRIORITY.copy()

    # Boost priority for needed components
    for item in needed_items:
        recipe = get_item_recipe(item)
        if recipe:
            for comp in recipe:
                priority[comp] = priority.get(comp, 3) + 2

    return priority
