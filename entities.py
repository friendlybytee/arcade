from dataclasses import dataclass, field

import config

# типы событий контракта бэкенда и фронтенда
EVENT_STAR_COLLECTED = "star_collected"
EVENT_NEAR_MISS = "near_miss"
EVENT_SHIELD_PICKED = "shield_picked"
EVENT_SHIELD_BROKEN = "shield_broken"
EVENT_PLAYER_CRASHED = "player_crashed"
EVENT_ASTEROID_HIT_PLANET = "asteroid_hit_planet"
EVENT_COMET_WARNING_STARTED = "comet_warning_started"
EVENT_REVERSE_WARNING_STARTED = "reverse_warning_started"
EVENT_ORBIT_REVERSED = "orbit_reversed"
EVENT_DIFFICULTY_UP = "difficulty_up"


@dataclass
class Player:
    x: float
    y: float
    angle: float
    orbit_index: int
    is_jumping: bool = False
    has_shield: bool = False
    invulnerable_timer: float = 0.0
    radius: float = config.PLAYER_RADIUS


@dataclass
class Asteroid:
    id: int
    x: float
    y: float
    radius: float
    angle: float = 0.0
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class Satellite:
    id: int
    x: float
    y: float
    radius: float
    angle: float
    orbit_index: int = 0
    direction: int = 1
    traveled_angle: float = 0.0


@dataclass
class Comet:
    id: int
    x: float
    y: float
    radius: float
    angle: float = 0.0
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class CometWarning:
    id: int
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    time_left: float
    total_time: float


@dataclass
class Star:
    id: int
    x: float
    y: float
    radius: float
    angle: float = 0.0
    orbit_index: int = 0


@dataclass
class ShieldBonus:
    id: int
    x: float
    y: float
    radius: float
    angle: float = 0.0
    orbit_index: int = 0


# ключи data для событий
# star_collected – x, y, points, multiplier
# near_miss – x, y, points
# shield_picked – x, y
# shield_broken – x, y
# player_crashed – x, y
# asteroid_hit_planet – x, y
# comet_warning_started – start_x, start_y, end_x, end_y
# reverse_warning_started – пустой словарь
# orbit_reversed – new_direction
# difficulty_up – stage
@dataclass
class GameEvent:
    type: str
    data: dict[str, int | float] = field(default_factory=dict)


@dataclass
class Record:
    id: int
    score: int
    survival_time: float
    created_at: str
