import math

import pymunk

import config
from entities import Asteroid, Player

# типы коллизий в pymunk
COLLISION_PLAYER = 1
COLLISION_PLANET = 2
COLLISION_ASTEROID = 3


# физический мир игры на основе pymunk
class PhysicsWorld:
    def __init__(self) -> None:
        self.space = pymunk.Space()
        self.space.gravity = (0.0, 0.0)
        self._asteroids: dict[int, tuple[pymunk.Body, pymunk.Circle]] = {}
        self._shape_to_asteroid: dict[pymunk.Shape, int] = {}
        self._pending_planet_hits: set[int] = set()
        self._pending_player_hits: set[int] = set()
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

        # шарик игрока как динамический сенсор без гравитации
        self.player_body = pymunk.Body(1.0, 1.0, body_type=pymunk.Body.DYNAMIC)
        self.player_shape = pymunk.Circle(self.player_body, config.PLAYER_RADIUS)
        self.player_shape.sensor = True
        self.player_shape.collision_type = COLLISION_PLAYER
        self.space.add(self.player_body, self.player_shape)

        self._register_collision_handlers()
        self._update_player_body_position()

    def _register_collision_handlers(self) -> None:
        self._bind_begin_handler(
            COLLISION_ASTEROID,
            COLLISION_PLANET,
            self._on_asteroid_hit_planet,
        )
        self._bind_begin_handler(
            COLLISION_PLAYER,
            COLLISION_ASTEROID,
            self._on_player_hit_asteroid,
        )

    def _bind_begin_handler(self, type_a: int, type_b: int, callback) -> None:
        if hasattr(self.space, "add_collision_handler"):
            handler = self.space.add_collision_handler(type_a, type_b)
            handler.begin = callback
        else:
            self.space.on_collision(type_a, type_b, begin=callback)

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

    def reset(self) -> None:
        for asteroid_id in list(self._asteroids.keys()):
            self.remove_asteroid(asteroid_id)

        self._pending_planet_hits.clear()
        self._pending_player_hits.clear()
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
        if item is None:
            return
        body, shape = item
        self._shape_to_asteroid.pop(shape, None)
        self.space.remove(body, shape)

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
    ) -> tuple[list[Asteroid], list[Asteroid]]:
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

        self.space.step(dt)

        # удаление тел безопасно выполняется уже после шага pymunk
        planet_hits: list[Asteroid] = []
        for asteroid_id in list(self._pending_planet_hits):
            snap = self._snapshot_asteroid(asteroid_id)
            if snap is not None:
                planet_hits.append(snap)

        player_hits: list[Asteroid] = []
        for asteroid_id in list(self._pending_player_hits):
            snap = self._snapshot_asteroid(asteroid_id)
            if snap is not None:
                player_hits.append(snap)

        for asteroid_id in list(self._pending_planet_hits):
            self.remove_asteroid(asteroid_id)

        offscreen_ids = [
            asteroid_id
            for asteroid_id, (body, _) in self._asteroids.items()
            if self._is_out_of_bounds(body.position.x, body.position.y)
        ]
        for asteroid_id in offscreen_ids:
            self.remove_asteroid(asteroid_id)

        return planet_hits, player_hits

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
