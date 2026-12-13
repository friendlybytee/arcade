import math
import random

import config
from entities import (
    EVENT_ASTEROID_HIT_PLANET,
    EVENT_PLAYER_CRASHED,
    Asteroid,
    Comet,
    CometWarning,
    GameEvent,
    Player,
    Satellite,
    ShieldBonus,
    Star,
)
from physics import PhysicsWorld


# главный класс игровой логики бэкенда
class GameEngine:
    def __init__(self) -> None:
        self.physics = PhysicsWorld()
        self.state = "playing"
        self.score = 0
        self.survival_time = 0.0
        self.multiplier = config.MULTIPLIER_MIN
        self.multiplier_timer = 0.0
        self.difficulty_stage = 0
        self.orbit_direction = config.INITIAL_ORBIT_DIRECTION
        self.reverse_warning_timer = 0.0
        self.player = self._make_start_player()
        self.asteroids: list[Asteroid] = []
        self.satellites: list[Satellite] = []
        self.comets: list[Comet] = []
        self.comet_warnings: list[CometWarning] = []
        self.stars: list[Star] = []
        self.shields: list[ShieldBonus] = []
        self._bonus_score = 0
        self._asteroid_spawn_timer = 0.0
        self.restart()

    def _make_start_player(self) -> Player:
        radius = config.ORBIT_RADII[config.START_ORBIT_INDEX]
        return Player(
            x=config.PLANET_X + radius,
            y=config.PLANET_Y,
            angle=0.0,
            orbit_index=config.START_ORBIT_INDEX,
        )

    def restart(self) -> None:
        self.physics.reset()
        self.state = "playing"
        self.score = 0
        self.survival_time = 0.0
        self.multiplier = config.MULTIPLIER_MIN
        self.multiplier_timer = 0.0
        self.difficulty_stage = 0
        self.orbit_direction = config.INITIAL_ORBIT_DIRECTION
        self.reverse_warning_timer = 0.0
        self.player = self._make_start_player()
        self.physics.sync_player(self.player)
        self.asteroids = []
        self.satellites = []
        self.comets = []
        self.comet_warnings = []
        self.stars = []
        self.shields = []
        self._bonus_score = 0
        self._asteroid_spawn_timer = config.ASTEROID_BASE_SPAWN_INTERVAL * 0.5

    def move_out(self) -> None:
        if self.state != "playing":
            return
        self.physics.start_orbit_jump(1)

    def move_in(self) -> None:
        if self.state != "playing":
            return
        self.physics.start_orbit_jump(-1)

    def toggle_pause(self) -> None:
        if self.state == "playing":
            self.state = "paused"
        elif self.state == "paused":
            self.state = "playing"

    def update(self, dt: float) -> list[GameEvent]:
        if self.state != "playing":
            return []

        step_dt = min(max(dt, 0.0), config.MAX_DT)
        if step_dt == 0.0:
            return []

        events: list[GameEvent] = []
        self.survival_time += step_dt
        self.score = self._bonus_score + int(
            self.survival_time * config.SURVIVAL_POINTS_PER_SECOND + 1e-9
        )

        self._asteroid_spawn_timer -= step_dt
        if self._asteroid_spawn_timer <= 0.0:
            self._spawn_asteroid()
            self._asteroid_spawn_timer = config.ASTEROID_BASE_SPAWN_INTERVAL

        planet_hits, player_hits = self.physics.step(
            step_dt,
            config.PLAYER_BASE_ANGULAR_SPEED,
            self.orbit_direction,
        )
        self.physics.sync_player(self.player)

        for hit in planet_hits:
            events.append(
                GameEvent(
                    EVENT_ASTEROID_HIT_PLANET,
                    {"x": hit.x, "y": hit.y},
                )
            )

        if player_hits:
            self.state = "game_over"
            events.append(
                GameEvent(
                    EVENT_PLAYER_CRASHED,
                    {"x": self.player.x, "y": self.player.y},
                )
            )

        self.asteroids = self.physics.get_asteroids()
        return events

    def _spawn_asteroid(self) -> None:
        side = random.randint(0, 3)
        margin = config.SPAWN_MARGIN
        if side == 0:
            x = -margin
            y = random.uniform(0.0, config.SCREEN_HEIGHT)
        elif side == 1:
            x = config.SCREEN_WIDTH + margin
            y = random.uniform(0.0, config.SCREEN_HEIGHT)
        elif side == 2:
            x = random.uniform(0.0, config.SCREEN_WIDTH)
            y = config.SCREEN_HEIGHT + margin
        else:
            x = random.uniform(0.0, config.SCREEN_WIDTH)
            y = -margin

        # цель внутри зоны орбит – часть астероидов летит в планету, часть пересекает орбиты
        target_angle = random.uniform(0.0, math.tau)
        target_dist = random.uniform(0.0, config.ORBIT_RADII[-1] + 20.0)
        tx = config.PLANET_X + target_dist * math.cos(target_angle)
        ty = config.PLANET_Y + target_dist * math.sin(target_angle)

        dx = tx - x
        dy = ty - y
        dist = math.hypot(dx, dy) or 1.0
        speed = config.ASTEROID_BASE_SPEED * random.uniform(0.85, 1.15)
        vx = dx / dist * speed
        vy = dy / dist * speed
        radius = random.uniform(config.ASTEROID_MIN_RADIUS, config.ASTEROID_MAX_RADIUS)
        spin = random.uniform(-2.0, 2.0)

        self.physics.spawn_asteroid(x, y, vx, vy, radius, spin)
