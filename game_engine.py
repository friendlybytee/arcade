import math
import random

import config
from entities import (
    EVENT_ASTEROID_HIT_PLANET,
    EVENT_NEAR_MISS,
    EVENT_PLAYER_CRASHED,
    EVENT_SHIELD_BROKEN,
    EVENT_SHIELD_PICKED,
    EVENT_STAR_COLLECTED,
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
        self._star_spawn_timer = 0.0
        self._shield_spawn_timer = 0.0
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
        self._star_spawn_timer = config.STAR_SPAWN_INTERVAL * 0.5
        self._shield_spawn_timer = config.SHIELD_SPAWN_INTERVAL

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

        if self.player.invulnerable_timer > 0.0:
            self.player.invulnerable_timer = max(
                0.0, self.player.invulnerable_timer - step_dt
            )

        if self.multiplier_timer > 0.0:
            self.multiplier_timer = max(0.0, self.multiplier_timer - step_dt)
            if self.multiplier_timer == 0.0:
                self.multiplier = config.MULTIPLIER_MIN

        self._update_spawners(step_dt)

        step_result = self.physics.step(
            step_dt,
            config.PLAYER_BASE_ANGULAR_SPEED,
            self.orbit_direction,
        )
        self.physics.sync_player(self.player)

        for hit in step_result.planet_hits:
            events.append(
                GameEvent(
                    EVENT_ASTEROID_HIT_PLANET,
                    {"x": hit.x, "y": hit.y},
                )
            )

        for star in step_result.collected_stars:
            if self.multiplier_timer > 0.0:
                self.multiplier = min(self.multiplier + 1, config.MULTIPLIER_MAX)
            else:
                self.multiplier = config.MULTIPLIER_MIN
            self.multiplier_timer = config.MULTIPLIER_WINDOW
            points = config.STAR_POINTS * self.multiplier
            self._bonus_score += points
            events.append(
                GameEvent(
                    EVENT_STAR_COLLECTED,
                    {
                        "x": star.x,
                        "y": star.y,
                        "points": points,
                        "multiplier": self.multiplier,
                    },
                )
            )

        for shield in step_result.collected_shields:
            self.player.has_shield = True
            events.append(
                GameEvent(
                    EVENT_SHIELD_PICKED,
                    {"x": shield.x, "y": shield.y},
                )
            )

        crashed = False
        if step_result.player_hits:
            if self.player.invulnerable_timer > 0.0:
                pass
            elif self.player.has_shield:
                self.player.has_shield = False
                self.player.invulnerable_timer = config.SHIELD_INVULNERABLE_DURATION
                for hit in step_result.player_hits:
                    self.physics.remove_asteroid(hit.id)
                events.append(
                    GameEvent(
                        EVENT_SHIELD_BROKEN,
                        {"x": self.player.x, "y": self.player.y},
                    )
                )
            else:
                crashed = True
                self.state = "game_over"
                events.append(
                    GameEvent(
                        EVENT_PLAYER_CRASHED,
                        {"x": self.player.x, "y": self.player.y},
                    )
                )

        if not crashed:
            for _obs in step_result.near_misses:
                points = config.NEAR_MISS_POINTS * self.multiplier
                self._bonus_score += points
                events.append(
                    GameEvent(
                        EVENT_NEAR_MISS,
                        {
                            "x": self.player.x,
                            "y": self.player.y,
                            "points": points,
                        },
                    )
                )

        self.score = self._bonus_score + int(
            self.survival_time * config.SURVIVAL_POINTS_PER_SECOND + 1e-9
        )
        self.asteroids = self.physics.get_asteroids()
        self.stars = self.physics.get_stars()
        self.shields = self.physics.get_shields()
        return events

    def _update_spawners(self, step_dt: float) -> None:
        self._asteroid_spawn_timer -= step_dt
        if self._asteroid_spawn_timer <= 0.0:
            self._spawn_asteroid()
            self._asteroid_spawn_timer = config.ASTEROID_BASE_SPAWN_INTERVAL

        self._star_spawn_timer = max(0.0, self._star_spawn_timer - step_dt)
        if (
            self._star_spawn_timer <= 0.0
            and self.physics.star_count() < config.MAX_ACTIVE_STARS
        ):
            if self._spawn_star():
                self._star_spawn_timer = config.STAR_SPAWN_INTERVAL

        if not self.player.has_shield and self.physics.shield_count() == 0:
            self._shield_spawn_timer -= step_dt
            if self._shield_spawn_timer <= 0.0:
                if self._spawn_shield():
                    self._shield_spawn_timer = config.SHIELD_SPAWN_INTERVAL

    def _find_bonus_spot(self) -> tuple[int, float] | None:
        existing_positions = [
            (star.x, star.y) for star in self.physics.get_stars()
        ] + [
            (shield.x, shield.y) for shield in self.physics.get_shields()
        ]

        for _ in range(24):
            orbit_index = random.randrange(len(config.ORBIT_RADII))
            offset = random.uniform(1.0, math.tau - 0.8)
            angle = (self.player.angle + self.orbit_direction * offset) % math.tau
            radius = config.ORBIT_RADII[orbit_index]
            x = config.PLANET_X + radius * math.cos(angle)
            y = config.PLANET_Y + radius * math.sin(angle)

            if (
                math.hypot(x - self.player.x, y - self.player.y)
                < config.BONUS_MIN_PLAYER_DISTANCE
            ):
                continue

            if any(
                math.hypot(x - ex, y - ey) < config.BONUS_MIN_ITEM_DISTANCE
                for ex, ey in existing_positions
            ):
                continue

            return orbit_index, angle

        return None

    def _spawn_star(self) -> bool:
        spot = self._find_bonus_spot()
        if spot is None:
            return False
        orbit_index, angle = spot
        self.physics.spawn_star(orbit_index, angle)
        return True

    def _spawn_shield(self) -> bool:
        if self.player.has_shield or self.physics.shield_count() > 0:
            return False
        spot = self._find_bonus_spot()
        if spot is None:
            return False
        orbit_index, angle = spot
        self.physics.spawn_shield(orbit_index, angle)
        return True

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
