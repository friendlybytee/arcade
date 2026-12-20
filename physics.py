from dataclasses import dataclass, field
import math

import pymunk

import config
from entities import Asteroid, Player, ShieldBonus, Star

# типы коллизий в pymunk
COLLISION_PLAYER = 1
COLLISION_PLANET = 2
COLLISION_ASTEROID = 3
COLLISION_STAR = 4
COLLISION_SHIELD = 5
COLLISION_NEAR_MISS = 6


@dataclass
class PhysicsStepResult:
    planet_hits: list[Asteroid] = field(default_factory=list)
    player_hits: list[Asteroid] = field(default_factory=list)
    near_misses: list[Asteroid] = field(default_factory=list)
    collected_stars: list[Star] = field(default_factory=list)
    collected_shields: list[ShieldBonus] = field(default_factory=list)


# физический мир игры на основе pymunk
class PhysicsWorld:
    def __init__(self) -> None:
        self.space = pymunk.Space()
        self.space.gravity = (0.0, 0.0)
        self._asteroids: dict[int, tuple[pymunk.Body, pymunk.Circle]] = {}
        self._shape_to_asteroid: dict[pymunk.Shape, int] = {}
        self._stars: dict[int, tuple[pymunk.Body, pymunk.Circle, int, float]] = {}
        self._shape_to_star: dict[pymunk.Shape, int] = {}
        self._shields: dict[int, tuple[pymunk.Body, pymunk.Circle, int, float]] = {}
        self._shape_to_shield: dict[pymunk.Shape, int] = {}

        self._pending_planet_hits: set[int] = set()
        self._pending_player_hits: set[int] = set()
        self._pending_star_pickups: set[int] = set()
        self._pending_shield_pickups: set[int] = set()
        self._current_near_miss_ids: set[int] = set()

        self._near_miss_active: set[int] = set()
        self._near_miss_awarded: set[int] = set()
        self._near_miss_blocked: set[int] = set()
        self._next_id = 1

        self.orbit_index = config.START_ORBIT_INDEX
        self._target_orbit_index = config.START_ORBIT_INDEX
        self.angle = 0.0
        self.is_jumping = False
        self._jump_start_radius = config.ORBIT_RADII[self.orbit_index]
        self._jump_target_radius = self._jump_start_radius
        self._jump_elapsed = 0.0
        self._current_radius = self._jump_start_radius

        # планета в центре как статический сенсор
        self.planet_shape = pymunk.Circle(
            self.space.static_body,
            config.PLANET_RADIUS,
            (config.PLANET_X, config.PLANET_Y),
        )
        self.planet_shape.sensor = True
        self.planet_shape.collision_type = COLLISION_PLANET
        self.space.add(self.planet_shape)

        # шарик игрока и внешний сенсор зоны near-miss на одном теле
        self.player_body = pymunk.Body(1.0, 1.0, body_type=pymunk.Body.DYNAMIC)
        self.player_shape = pymunk.Circle(self.player_body, config.PLAYER_RADIUS)
        self.player_shape.sensor = True
        self.player_shape.collision_type = COLLISION_PLAYER

        self.near_miss_shape = pymunk.Circle(
            self.player_body,
            config.PLAYER_RADIUS + config.NEAR_MISS_MARGIN,
        )
        self.near_miss_shape.sensor = True
        self.near_miss_shape.collision_type = COLLISION_NEAR_MISS

        self.space.add(self.player_body, self.player_shape, self.near_miss_shape)

        self._register_collision_handlers()
        self._update_player_body_position()

    def _register_collision_handlers(self) -> None:
        self._bind_collision_handler(
            COLLISION_ASTEROID,
            COLLISION_PLANET,
            begin=self._on_asteroid_hit_planet,
            pre_solve=self._on_asteroid_hit_planet,
        )
        self._bind_collision_handler(
            COLLISION_PLAYER,
            COLLISION_ASTEROID,
            begin=self._on_player_hit_asteroid,
            pre_solve=self._on_player_hit_asteroid,
        )
        self._bind_collision_handler(
            COLLISION_NEAR_MISS,
            COLLISION_ASTEROID,
            begin=self._on_player_near_asteroid,
            pre_solve=self._on_player_near_asteroid,
        )
        self._bind_collision_handler(
            COLLISION_PLAYER,
            COLLISION_STAR,
            begin=self._on_player_pick_star,
            pre_solve=self._on_player_pick_star,
        )
        self._bind_collision_handler(
            COLLISION_PLAYER,
            COLLISION_SHIELD,
            begin=self._on_player_pick_shield,
            pre_solve=self._on_player_pick_shield,
        )

    def _bind_collision_handler(
        self,
        type_a: int,
        type_b: int,
        begin=None,
        pre_solve=None,
    ) -> None:
        if hasattr(self.space, "add_collision_handler"):
            handler = self.space.add_collision_handler(type_a, type_b)
            if begin is not None:
                handler.begin = begin
            if pre_solve is not None:
                handler.pre_solve = pre_solve
        else:
            self.space.on_collision(type_a, type_b, begin=begin, pre_solve=pre_solve)

    def _on_asteroid_hit_planet(self, arbiter, space, data) -> bool:
        asteroid_shape = arbiter.shapes[0]
        asteroid_id = self._shape_to_asteroid.get(asteroid_shape)
        if asteroid_id is not None:
            self._pending_planet_hits.add(asteroid_id)
        return True

    def _on_player_hit_asteroid(self, arbiter, space, data) -> bool:
        asteroid_shape = arbiter.shapes[1]
        asteroid_id = self._shape_to_asteroid.get(asteroid_shape)
        if asteroid_id is not None:
            self._pending_player_hits.add(asteroid_id)
        return True

    def _on_player_near_asteroid(self, arbiter, space, data) -> bool:
        asteroid_shape = arbiter.shapes[1]
        asteroid_id = self._shape_to_asteroid.get(asteroid_shape)
        if asteroid_id is not None:
            self._current_near_miss_ids.add(asteroid_id)
        return True

    def _on_player_pick_star(self, arbiter, space, data) -> bool:
        star_shape = arbiter.shapes[1]
        star_id = self._shape_to_star.get(star_shape)
        if star_id is not None:
            self._pending_star_pickups.add(star_id)
        return True

    def _on_player_pick_shield(self, arbiter, space, data) -> bool:
        shield_shape = arbiter.shapes[1]
        shield_id = self._shape_to_shield.get(shield_shape)
        if shield_id is not None:
            self._pending_shield_pickups.add(shield_id)
        return True

    def reset(self) -> None:
        for asteroid_id in list(self._asteroids.keys()):
            self.remove_asteroid(asteroid_id)
        for star_id in list(self._stars.keys()):
            self.remove_star(star_id)
        for shield_id in list(self._shields.keys()):
            self.remove_shield(shield_id)

        self._pending_planet_hits.clear()
        self._pending_player_hits.clear()
        self._pending_star_pickups.clear()
        self._pending_shield_pickups.clear()
        self._current_near_miss_ids.clear()
        self._near_miss_active.clear()
        self._near_miss_awarded.clear()
        self._near_miss_blocked.clear()
        self._next_id = 1

        self.orbit_index = config.START_ORBIT_INDEX
        self._target_orbit_index = config.START_ORBIT_INDEX
        self.angle = 0.0
        self.is_jumping = False
        self._jump_start_radius = config.ORBIT_RADII[self.orbit_index]
        self._jump_target_radius = self._jump_start_radius
        self._jump_elapsed = 0.0
        self._current_radius = self._jump_start_radius
        self._update_player_body_position()

    def start_orbit_jump(self, delta: int) -> bool:
        if self.is_jumping:
            return False
        new_index = self.orbit_index + delta
        if not 0 <= new_index < len(config.ORBIT_RADII):
            return False

        self.is_jumping = True
        self._target_orbit_index = new_index
        self._jump_start_radius = config.ORBIT_RADII[self.orbit_index]
        self._jump_target_radius = config.ORBIT_RADII[new_index]
        self._jump_elapsed = 0.0
        return True

    def spawn_asteroid(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        radius: float,
        angular_velocity: float = 0.0,
    ) -> int:
        asteroid_id = self._next_id
        self._next_id += 1

        body = pymunk.Body(1.0, 1.0, body_type=pymunk.Body.DYNAMIC)
        body.position = (x, y)
        body.velocity = (vx, vy)
        body.angular_velocity = angular_velocity

        shape = pymunk.Circle(body, radius)
        shape.sensor = True
        shape.collision_type = COLLISION_ASTEROID

        self.space.add(body, shape)
        self._asteroids[asteroid_id] = (body, shape)
        self._shape_to_asteroid[shape] = asteroid_id
        return asteroid_id

    def remove_asteroid(self, asteroid_id: int) -> None:
        item = self._asteroids.pop(asteroid_id, None)
        self._near_miss_active.discard(asteroid_id)
        self._near_miss_awarded.discard(asteroid_id)
        self._near_miss_blocked.discard(asteroid_id)
        if item is None:
            return
        body, shape = item
        self._shape_to_asteroid.pop(shape, None)
        self.space.remove(body, shape)

    def spawn_star(self, orbit_index: int, angle: float) -> int:
        star_id = self._next_id
        self._next_id += 1

        orbit_radius = config.ORBIT_RADII[orbit_index]
        x = config.PLANET_X + orbit_radius * math.cos(angle)
        y = config.PLANET_Y + orbit_radius * math.sin(angle)

        body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        body.position = (x, y)

        shape = pymunk.Circle(body, config.STAR_RADIUS)
        shape.sensor = True
        shape.collision_type = COLLISION_STAR

        self.space.add(body, shape)
        self._stars[star_id] = (body, shape, orbit_index, angle)
        self._shape_to_star[shape] = star_id
        return star_id

    def remove_star(self, star_id: int) -> None:
        item = self._stars.pop(star_id, None)
        if item is None:
            return
        body, shape, _, _ = item
        self._shape_to_star.pop(shape, None)
        self.space.remove(body, shape)

    def spawn_shield(self, orbit_index: int, angle: float) -> int:
        shield_id = self._next_id
        self._next_id += 1

        orbit_radius = config.ORBIT_RADII[orbit_index]
        x = config.PLANET_X + orbit_radius * math.cos(angle)
        y = config.PLANET_Y + orbit_radius * math.sin(angle)

        body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        body.position = (x, y)

        shape = pymunk.Circle(body, config.SHIELD_RADIUS)
        shape.sensor = True
        shape.collision_type = COLLISION_SHIELD

        self.space.add(body, shape)
        self._shields[shield_id] = (body, shape, orbit_index, angle)
        self._shape_to_shield[shape] = shield_id
        return shield_id

    def remove_shield(self, shield_id: int) -> None:
        item = self._shields.pop(shield_id, None)
        if item is None:
            return
        body, shape, _, _ = item
        self._shape_to_shield.pop(shape, None)
        self.space.remove(body, shape)

    def star_count(self) -> int:
        return len(self._stars)

    def shield_count(self) -> int:
        return len(self._shields)

    def _update_player_body_position(self) -> None:
        px = config.PLANET_X + self._current_radius * math.cos(self.angle)
        py = config.PLANET_Y + self._current_radius * math.sin(self.angle)
        self.player_body.position = (px, py)
        self.player_body.velocity = (0.0, 0.0)

    def _snapshot_asteroid(self, asteroid_id: int) -> Asteroid | None:
        item = self._asteroids.get(asteroid_id)
        if item is None:
            return None
        body, shape = item
        return Asteroid(
            id=asteroid_id,
            x=float(body.position.x),
            y=float(body.position.y),
            radius=float(shape.radius),
            angle=float(body.angle),
            vx=float(body.velocity.x),
            vy=float(body.velocity.y),
        )

    def _snapshot_star(self, star_id: int) -> Star | None:
        item = self._stars.get(star_id)
        if item is None:
            return None
        body, shape, orbit_index, angle = item
        return Star(
            id=star_id,
            x=float(body.position.x),
            y=float(body.position.y),
            radius=float(shape.radius),
            angle=float(angle),
            orbit_index=orbit_index,
        )

    def _snapshot_shield(self, shield_id: int) -> ShieldBonus | None:
        item = self._shields.get(shield_id)
        if item is None:
            return None
        body, shape, orbit_index, angle = item
        return ShieldBonus(
            id=shield_id,
            x=float(body.position.x),
            y=float(body.position.y),
            radius=float(shape.radius),
            angle=float(angle),
            orbit_index=orbit_index,
        )

    def _is_out_of_bounds(self, x: float, y: float) -> bool:
        margin = config.DESPAWN_MARGIN
        return (
            x < -margin
            or x > config.SCREEN_WIDTH + margin
            or y < -margin
            or y > config.SCREEN_HEIGHT + margin
        )

    def step(
        self,
        dt: float,
        angular_speed: float,
        orbit_direction: int,
    ) -> PhysicsStepResult:
        self.angle = (self.angle + angular_speed * orbit_direction * dt) % math.tau

        if self.is_jumping:
            self._jump_elapsed += dt
            progress = min(self._jump_elapsed / config.ORBIT_JUMP_DURATION, 1.0)
            self._current_radius = (
                self._jump_start_radius
                + (self._jump_target_radius - self._jump_start_radius) * progress
            )
            if progress >= 1.0:
                self.is_jumping = False
                self.orbit_index = self._target_orbit_index
                self._current_radius = config.ORBIT_RADII[self.orbit_index]

        self._update_player_body_position()
        self._pending_planet_hits.clear()
        self._pending_player_hits.clear()
        self._pending_star_pickups.clear()
        self._pending_shield_pickups.clear()
        self._current_near_miss_ids.clear()

        self.space.step(dt)

        result = PhysicsStepResult()

        # препятствия, столкнувшиеся с игроком, исключаются из near-miss
        for asteroid_id in list(self._pending_player_hits):
            self._near_miss_blocked.add(asteroid_id)
            self._near_miss_active.discard(asteroid_id)
            snap = self._snapshot_asteroid(asteroid_id)
            if snap is not None:
                result.player_hits.append(snap)

        # фиксируем препятствия, вошедшие в зону near-miss без столкновения
        for asteroid_id in self._current_near_miss_ids:
            if (
                asteroid_id not in self._near_miss_blocked
                and asteroid_id not in self._near_miss_awarded
            ):
                self._near_miss_active.add(asteroid_id)

        # засчитываем near-miss, когда объект безопасно вышел из зоны или исчез о планету
        for asteroid_id in list(self._near_miss_active):
            if (
                asteroid_id in self._near_miss_blocked
                or asteroid_id in self._near_miss_awarded
            ):
                self._near_miss_active.discard(asteroid_id)
                continue

            exited_zone = asteroid_id not in self._current_near_miss_ids
            hit_planet = asteroid_id in self._pending_planet_hits
            if exited_zone or hit_planet:
                self._near_miss_active.discard(asteroid_id)
                self._near_miss_awarded.add(asteroid_id)
                snap = self._snapshot_asteroid(asteroid_id)
                if snap is not None:
                    result.near_misses.append(snap)

        for asteroid_id in list(self._pending_planet_hits):
            snap = self._snapshot_asteroid(asteroid_id)
            if snap is not None:
                result.planet_hits.append(snap)

        for star_id in list(self._pending_star_pickups):
            snap = self._snapshot_star(star_id)
            if snap is not None:
                result.collected_stars.append(snap)

        for shield_id in list(self._pending_shield_pickups):
            snap = self._snapshot_shield(shield_id)
            if snap is not None:
                result.collected_shields.append(snap)

        # удаление тел безопасно выполняется уже после шага pymunk
        for asteroid_id in list(self._pending_planet_hits):
            self.remove_asteroid(asteroid_id)
        for star_id in list(self._pending_star_pickups):
            self.remove_star(star_id)
        for shield_id in list(self._pending_shield_pickups):
            self.remove_shield(shield_id)

        offscreen_ids = [
            asteroid_id
            for asteroid_id, (body, _) in self._asteroids.items()
            if self._is_out_of_bounds(body.position.x, body.position.y)
        ]
        for asteroid_id in offscreen_ids:
            self.remove_asteroid(asteroid_id)

        return result

    def sync_player(self, player: Player) -> None:
        player.x = float(self.player_body.position.x)
        player.y = float(self.player_body.position.y)
        player.angle = float(self.angle)
        player.orbit_index = self.orbit_index
        player.is_jumping = self.is_jumping

    def get_asteroids(self) -> list[Asteroid]:
        result: list[Asteroid] = []
        for asteroid_id in self._asteroids:
            snap = self._snapshot_asteroid(asteroid_id)
            if snap is not None:
                result.append(snap)
        return result

    def get_stars(self) -> list[Star]:
        result: list[Star] = []
        for star_id in self._stars:
            snap = self._snapshot_star(star_id)
            if snap is not None:
                result.append(snap)
        return result

    def get_shields(self) -> list[ShieldBonus]:
        result: list[ShieldBonus] = []
        for shield_id in self._shields:
            snap = self._snapshot_shield(shield_id)
            if snap is not None:
                result.append(snap)
        return result
