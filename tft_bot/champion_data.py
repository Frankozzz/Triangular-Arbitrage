"""
Champion data including costs, traits, and tier rankings.
This data should be updated for each TFT set.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set
from enum import Enum


class Trait(Enum):
    """Available traits in the current set."""
    # Origin traits
    ARCANA = "Arcana"
    CHRONO = "Chrono"
    DRAGON = "Dragon"
    DRUID = "Druid"
    ELDRITCH = "Eldritch"
    FAERIE = "Faerie"
    FROST = "Frost"
    HONEYMANCY = "Honeymancy"
    PORTAL = "Portal"
    PYRO = "Pyro"
    SUGARCRAFT = "Sugarcraft"
    WITCHCRAFT = "Witchcraft"

    # Class traits
    BASTION = "Bastion"
    BLASTER = "Blaster"
    HUNTER = "Hunter"
    INCANTOR = "Incantor"
    MAGE = "Mage"
    MULTISTRIKER = "Multistriker"
    PRESERVER = "Preserver"
    SCHOLAR = "Scholar"
    SHAPESHIFTER = "Shapeshifter"
    VANGUARD = "Vanguard"
    WARRIOR = "Warrior"


@dataclass
class Champion:
    """Champion data structure."""
    name: str
    cost: int
    traits: List[Trait]
    tier_rating: float  # S=5, A=4, B=3, C=2, D=1
    is_carry: bool = False
    best_items: List[str] = field(default_factory=list)


# Champion pool sizes by cost
CHAMPION_POOL_SIZE = {
    1: 29,  # 29 copies of each 1-cost
    2: 22,  # 22 copies of each 2-cost
    3: 18,  # 18 copies of each 3-cost
    4: 12,  # 12 copies of each 4-cost
    5: 10,  # 10 copies of each 5-cost
}

# Gold needed to buy champions by cost
CHAMPION_COSTS = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}

# Sell value (same as cost for most cases)
CHAMPION_SELL_VALUE = {
    1: {1: 1, 2: 3, 3: 9},      # 1-cost: 1-star, 2-star, 3-star
    2: {1: 2, 2: 6, 3: 18},     # 2-cost
    3: {1: 3, 2: 9, 3: 27},     # 3-cost
    4: {1: 4, 2: 12, 3: 36},    # 4-cost
    5: {1: 5, 2: 15, 3: 45},    # 5-cost
}

# Champion database (Update for current set)
CHAMPIONS: Dict[str, Champion] = {
    # 1-Cost Champions
    "Ziggs": Champion(
        name="Ziggs",
        cost=1,
        traits=[Trait.HONEYMANCY, Trait.INCANTOR],
        tier_rating=3.5,
        best_items=["BlueBuff", "JeweledGauntlet", "GiantSlayer"]
    ),
    "Twitch": Champion(
        name="Twitch",
        cost=1,
        traits=[Trait.FROST, Trait.HUNTER],
        tier_rating=3.0,
        best_items=["GuinsoosRageblade", "GiantSlayer", "LastWhisper"]
    ),
    "Soraka": Champion(
        name="Soraka",
        cost=1,
        traits=[Trait.SUGARCRAFT, Trait.MAGE],
        tier_rating=3.0,
        best_items=["SpearOfShojin", "Morellonomicon"]
    ),
    "Jax": Champion(
        name="Jax",
        cost=1,
        traits=[Trait.CHRONO, Trait.MULTISTRIKER],
        tier_rating=3.5,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Elise": Champion(
        name="Elise",
        cost=1,
        traits=[Trait.ELDRITCH, Trait.SHAPESHIFTER],
        tier_rating=2.5,
        best_items=["Warmogs", "DragonsClaw"]
    ),
    "Poppy": Champion(
        name="Poppy",
        cost=1,
        traits=[Trait.WITCHCRAFT, Trait.BASTION],
        tier_rating=3.0,
        best_items=["Warmogs", "Gargoyle", "BrambleVest"]
    ),
    "Seraphine": Champion(
        name="Seraphine",
        cost=1,
        traits=[Trait.FAERIE, Trait.MAGE],
        tier_rating=3.0,
        best_items=["SpearOfShojin", "Morellonomicon"]
    ),
    "Lillia": Champion(
        name="Lillia",
        cost=1,
        traits=[Trait.FAERIE, Trait.BASTION],
        tier_rating=3.5,
        best_items=["Warmogs", "Gargoyle", "DragonsClaw"]
    ),
    "Ashe": Champion(
        name="Ashe",
        cost=1,
        traits=[Trait.ELDRITCH, Trait.MULTISTRIKER],
        tier_rating=3.0,
        best_items=["GuinsoosRageblade", "RunaansHurricane", "GiantSlayer"]
    ),
    "Blitzcrank": Champion(
        name="Blitzcrank",
        cost=1,
        traits=[Trait.HONEYMANCY, Trait.VANGUARD],
        tier_rating=3.0,
        best_items=["Warmogs", "Gargoyle"]
    ),
    "Warwick": Champion(
        name="Warwick",
        cost=1,
        traits=[Trait.FROST, Trait.VANGUARD],
        tier_rating=3.5,
        best_items=["TitansResolve", "Warmogs", "DragonsClaw"]
    ),
    "Nomsy": Champion(
        name="Nomsy",
        cost=1,
        traits=[Trait.DRAGON, Trait.HUNTER],
        tier_rating=3.0,
        best_items=["GuinsoosRageblade", "GiantSlayer"]
    ),

    # 2-Cost Champions
    "Akali": Champion(
        name="Akali",
        cost=2,
        traits=[Trait.PYRO, Trait.WARRIOR, Trait.MULTISTRIKER],
        tier_rating=4.0,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Cassiopeia": Champion(
        name="Cassiopeia",
        cost=2,
        traits=[Trait.WITCHCRAFT, Trait.INCANTOR],
        tier_rating=3.5,
        best_items=["JeweledGauntlet", "BlueBuff", "Morellonomicon"]
    ),
    "Galio": Champion(
        name="Galio",
        cost=2,
        traits=[Trait.PORTAL, Trait.VANGUARD, Trait.MAGE],
        tier_rating=3.5,
        best_items=["Warmogs", "Gargoyle", "DragonsClaw"]
    ),
    "Nilah": Champion(
        name="Nilah",
        cost=2,
        traits=[Trait.ELDRITCH, Trait.WARRIOR],
        tier_rating=3.5,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Kog'Maw": Champion(
        name="Kog'Maw",
        cost=2,
        traits=[Trait.HONEYMANCY, Trait.HUNTER],
        tier_rating=3.5,
        is_carry=True,
        best_items=["GuinsoosRageblade", "GiantSlayer", "RunaansHurricane"]
    ),
    "Syndra": Champion(
        name="Syndra",
        cost=2,
        traits=[Trait.ELDRITCH, Trait.INCANTOR],
        tier_rating=3.5,
        best_items=["JeweledGauntlet", "BlueBuff", "Morellonomicon"]
    ),
    "Tristana": Champion(
        name="Tristana",
        cost=2,
        traits=[Trait.FAERIE, Trait.BLASTER],
        tier_rating=3.5,
        is_carry=True,
        best_items=["GuinsoosRageblade", "GiantSlayer", "InfinityEdge"]
    ),
    "Rumble": Champion(
        name="Rumble",
        cost=2,
        traits=[Trait.SUGARCRAFT, Trait.BLASTER, Trait.VANGUARD],
        tier_rating=3.5,
        best_items=["Warmogs", "Gargoyle", "TitansResolve"]
    ),
    "Zilean": Champion(
        name="Zilean",
        cost=2,
        traits=[Trait.CHRONO, Trait.FROST, Trait.PRESERVER],
        tier_rating=3.5,
        best_items=["SpearOfShojin", "Redemption"]
    ),
    "Shyvana": Champion(
        name="Shyvana",
        cost=2,
        traits=[Trait.DRAGON, Trait.SHAPESHIFTER],
        tier_rating=3.5,
        best_items=["TitansResolve", "Warmogs", "DragonsClaw"]
    ),

    # 3-Cost Champions
    "Jinx": Champion(
        name="Jinx",
        cost=3,
        traits=[Trait.SUGARCRAFT, Trait.HUNTER],
        tier_rating=4.0,
        is_carry=True,
        best_items=["GuinsoosRageblade", "GiantSlayer", "InfinityEdge"]
    ),
    "Katarina": Champion(
        name="Katarina",
        cost=3,
        traits=[Trait.FAERIE, Trait.WARRIOR],
        tier_rating=4.0,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Vex": Champion(
        name="Vex",
        cost=3,
        traits=[Trait.CHRONO, Trait.MAGE],
        tier_rating=3.5,
        best_items=["JeweledGauntlet", "BlueBuff", "Morellonomicon"]
    ),
    "Mordekaiser": Champion(
        name="Mordekaiser",
        cost=3,
        traits=[Trait.ELDRITCH, Trait.VANGUARD],
        tier_rating=4.0,
        best_items=["Warmogs", "Gargoyle", "DragonsClaw"]
    ),
    "Shen": Champion(
        name="Shen",
        cost=3,
        traits=[Trait.PYRO, Trait.BASTION],
        tier_rating=4.0,
        best_items=["Warmogs", "Gargoyle", "Redemption"]
    ),
    "Wukong": Champion(
        name="Wukong",
        cost=3,
        traits=[Trait.DRUID, Trait.VANGUARD],
        tier_rating=3.5,
        best_items=["Warmogs", "TitansResolve"]
    ),
    "Swain": Champion(
        name="Swain",
        cost=3,
        traits=[Trait.FROST, Trait.SHAPESHIFTER],
        tier_rating=3.5,
        best_items=["Warmogs", "DragonsClaw", "Gargoyle"]
    ),
    "Tahm Kench": Champion(
        name="Tahm Kench",
        cost=3,
        traits=[Trait.ARCANA, Trait.VANGUARD],
        tier_rating=3.5,
        best_items=["Warmogs", "Gargoyle"]
    ),
    "Hwei": Champion(
        name="Hwei",
        cost=3,
        traits=[Trait.FROST, Trait.BLASTER],
        tier_rating=4.0,
        is_carry=True,
        best_items=["JeweledGauntlet", "BlueBuff", "GiantSlayer"]
    ),
    "Ezreal": Champion(
        name="Ezreal",
        cost=3,
        traits=[Trait.PORTAL, Trait.BLASTER],
        tier_rating=3.5,
        best_items=["BlueBuff", "GiantSlayer", "JeweledGauntlet"]
    ),

    # 4-Cost Champions
    "Kalista": Champion(
        name="Kalista",
        cost=4,
        traits=[Trait.FAERIE, Trait.MULTISTRIKER],
        tier_rating=4.5,
        is_carry=True,
        best_items=["GuinsoosRageblade", "GiantSlayer", "RunaansHurricane"]
    ),
    "Olaf": Champion(
        name="Olaf",
        cost=4,
        traits=[Trait.FROST, Trait.HUNTER],
        tier_rating=4.5,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "LastWhisper"]
    ),
    "Fiora": Champion(
        name="Fiora",
        cost=4,
        traits=[Trait.WITCHCRAFT, Trait.WARRIOR],
        tier_rating=4.5,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Nasus": Champion(
        name="Nasus",
        cost=4,
        traits=[Trait.PYRO, Trait.SHAPESHIFTER],
        tier_rating=4.0,
        best_items=["Warmogs", "DragonsClaw", "TitansResolve"]
    ),
    "Taric": Champion(
        name="Taric",
        cost=4,
        traits=[Trait.PORTAL, Trait.BASTION],
        tier_rating=4.0,
        best_items=["Warmogs", "Gargoyle", "Redemption"]
    ),
    "Ryze": Champion(
        name="Ryze",
        cost=4,
        traits=[Trait.PORTAL, Trait.SCHOLAR],
        tier_rating=4.0,
        is_carry=True,
        best_items=["JeweledGauntlet", "BlueBuff", "GiantSlayer"]
    ),
    "Gwen": Champion(
        name="Gwen",
        cost=4,
        traits=[Trait.SUGARCRAFT, Trait.WARRIOR],
        tier_rating=4.5,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Veigar": Champion(
        name="Veigar",
        cost=4,
        traits=[Trait.HONEYMANCY, Trait.MAGE],
        tier_rating=4.0,
        is_carry=True,
        best_items=["JeweledGauntlet", "BlueBuff", "Morellonomicon"]
    ),
    "Nami": Champion(
        name="Nami",
        cost=4,
        traits=[Trait.ELDRITCH, Trait.MAGE],
        tier_rating=4.0,
        best_items=["SpearOfShojin", "Morellonomicon", "Redemption"]
    ),
    "Rakan": Champion(
        name="Rakan",
        cost=4,
        traits=[Trait.FAERIE, Trait.PRESERVER],
        tier_rating=4.0,
        best_items=["Warmogs", "Gargoyle", "Redemption"]
    ),

    # 5-Cost Champions
    "Diana": Champion(
        name="Diana",
        cost=5,
        traits=[Trait.FROST, Trait.BASTION],
        tier_rating=5.0,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "DragonsClaw"]
    ),
    "Milio": Champion(
        name="Milio",
        cost=5,
        traits=[Trait.FAERIE, Trait.SCHOLAR],
        tier_rating=4.5,
        best_items=["SpearOfShojin", "Redemption", "Morellonomicon"]
    ),
    "Camille": Champion(
        name="Camille",
        cost=5,
        traits=[Trait.CHRONO, Trait.MULTISTRIKER],
        tier_rating=5.0,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
    "Morgana": Champion(
        name="Morgana",
        cost=5,
        traits=[Trait.WITCHCRAFT, Trait.PRESERVER],
        tier_rating=4.5,
        best_items=["JeweledGauntlet", "BlueBuff", "Morellonomicon"]
    ),
    "Xerath": Champion(
        name="Xerath",
        cost=5,
        traits=[Trait.ARCANA, Trait.BLASTER],
        tier_rating=5.0,
        is_carry=True,
        best_items=["JeweledGauntlet", "BlueBuff", "GiantSlayer"]
    ),
    "Smolder": Champion(
        name="Smolder",
        cost=5,
        traits=[Trait.DRAGON, Trait.BLASTER],
        tier_rating=5.0,
        is_carry=True,
        best_items=["GuinsoosRageblade", "GiantSlayer", "InfinityEdge"]
    ),
    "Briar": Champion(
        name="Briar",
        cost=5,
        traits=[Trait.ELDRITCH, Trait.SHAPESHIFTER, Trait.BLASTER],
        tier_rating=5.0,
        is_carry=True,
        best_items=["TitansResolve", "Bloodthirster", "HandOfJustice"]
    ),
}


def get_champion_by_cost(cost: int) -> List[Champion]:
    """Get all champions of a specific cost."""
    return [c for c in CHAMPIONS.values() if c.cost == cost]


def get_champions_by_trait(trait: Trait) -> List[Champion]:
    """Get all champions with a specific trait."""
    return [c for c in CHAMPIONS.values() if trait in c.traits]


def get_carries() -> List[Champion]:
    """Get all carry champions."""
    return [c for c in CHAMPIONS.values() if c.is_carry]


def get_tier_list(min_rating: float = 4.0) -> List[Champion]:
    """Get champions above a certain tier rating."""
    return sorted(
        [c for c in CHAMPIONS.values() if c.tier_rating >= min_rating],
        key=lambda x: (-x.tier_rating, x.cost)
    )


# Trait thresholds for activation
TRAIT_THRESHOLDS = {
    Trait.ARCANA: [2, 3, 4, 5],
    Trait.CHRONO: [2, 4, 6],
    Trait.DRAGON: [2, 3],
    Trait.DRUID: [1],
    Trait.ELDRITCH: [3, 5, 7, 10],
    Trait.FAERIE: [3, 5, 7, 9],
    Trait.FROST: [3, 5, 7, 9],
    Trait.HONEYMANCY: [3, 5, 7],
    Trait.PORTAL: [3, 6, 8, 10],
    Trait.PYRO: [2, 3, 4, 5],
    Trait.SUGARCRAFT: [2, 4, 6],
    Trait.WITCHCRAFT: [2, 4, 6, 8],
    Trait.BASTION: [2, 4, 6, 8],
    Trait.BLASTER: [2, 4, 6],
    Trait.HUNTER: [2, 4, 6],
    Trait.INCANTOR: [2, 4],
    Trait.MAGE: [3, 5, 7, 9],
    Trait.MULTISTRIKER: [3, 5, 7, 9],
    Trait.PRESERVER: [2, 3, 4, 5],
    Trait.SCHOLAR: [2, 4, 6],
    Trait.SHAPESHIFTER: [2, 4, 6, 8],
    Trait.VANGUARD: [2, 4, 6],
    Trait.WARRIOR: [2, 4, 6],
}


# Strong compositions (meta comps)
META_COMPS = {
    "Faerie Carries": {
        "core_units": ["Kalista", "Katarina", "Rakan", "Milio"],
        "flex_units": ["Tristana", "Seraphine", "Lillia"],
        "main_carry": "Kalista",
        "traits": [Trait.FAERIE, Trait.MULTISTRIKER],
        "tier": "S",
    },
    "Frost Hunters": {
        "core_units": ["Olaf", "Diana", "Twitch", "Swain"],
        "flex_units": ["Warwick", "Zilean", "Hwei"],
        "main_carry": "Olaf",
        "traits": [Trait.FROST, Trait.HUNTER],
        "tier": "S",
    },
    "Eldritch": {
        "core_units": ["Briar", "Nami", "Mordekaiser", "Nilah"],
        "flex_units": ["Elise", "Ashe", "Syndra"],
        "main_carry": "Briar",
        "traits": [Trait.ELDRITCH, Trait.SHAPESHIFTER],
        "tier": "S",
    },
    "Sugarcraft Reroll": {
        "core_units": ["Jinx", "Gwen", "Soraka", "Rumble"],
        "flex_units": ["Veigar"],
        "main_carry": "Jinx",
        "traits": [Trait.SUGARCRAFT, Trait.HUNTER],
        "tier": "A",
    },
    "Portal Mages": {
        "core_units": ["Ryze", "Taric", "Galio", "Ezreal"],
        "flex_units": ["Vex", "Nami"],
        "main_carry": "Ryze",
        "traits": [Trait.PORTAL, Trait.MAGE],
        "tier": "A",
    },
    "Witchcraft Warriors": {
        "core_units": ["Fiora", "Morgana", "Cassiopeia", "Poppy"],
        "flex_units": ["Katarina", "Nilah"],
        "main_carry": "Fiora",
        "traits": [Trait.WITCHCRAFT, Trait.WARRIOR],
        "tier": "A",
    },
    "Dragon Blasters": {
        "core_units": ["Smolder", "Shyvana", "Nomsy"],
        "flex_units": ["Xerath", "Hwei", "Ezreal", "Tristana"],
        "main_carry": "Smolder",
        "traits": [Trait.DRAGON, Trait.BLASTER],
        "tier": "S",
    },
    "Chrono Multistrike": {
        "core_units": ["Camille", "Jax", "Vex", "Zilean"],
        "flex_units": ["Akali", "Ashe"],
        "main_carry": "Camille",
        "traits": [Trait.CHRONO, Trait.MULTISTRIKER],
        "tier": "S",
    },
}
