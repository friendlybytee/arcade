import math

import arcade

import config

BG_COLOR = (10, 12, 26)
ORBIT_COLOR = (70, 85, 130)
PLANET_COLOR = (75, 135, 220, 255)
PLAYER_COLOR = (255, 220, 90, 255)
ASTEROID_COLOR = (175, 115, 95, 255)
TEXT_COLOR = arcade.color.WHITE
FONT_NAME = "Arial"


class GameRenderer:
    def __init__(self) -> None:
        self.bg_color = BG_COLOR
        self.base_sprites = arcade.SpriteList()
        self.asteroid_sprites = arcade.SpriteList()
        self.asteroids_by_id: dict[int, arcade.Sprite] = {}

        planet_tex = arcade.make_circle_texture(int(config.PLANET_RADIUS * 2), PLANET_COLOR)
        self.planet_sprite = arcade.Sprite(planet_tex)
        self.planet_sprite.center_x = config.PLANET_X
        self.planet_sprite.center_y = config.PLANET_Y
        self.base_sprites.append(self.planet_sprite)

        player_tex = arcade.make_circle_texture(int(config.PLAYER_RADIUS * 2), PLAYER_COLOR)
        self.player_sprite = arcade.Sprite(player_tex)
        self.base_sprites.append(self.player_sprite)

        self.asteroid_tex = arcade.make_circle_texture(64, ASTEROID_COLOR)

        self.score_text = arcade.Text(
            "Очки: 0",
            20,
            config.SCREEN_HEIGHT - 40,
            TEXT_COLOR,
            20,
            font_name=FONT_NAME,
        )
        self.time_text = arcade.Text(
            "Время: 0.0 с",
            20,
            config.SCREEN_HEIGHT - 72,
            TEXT_COLOR,
            18,
            font_name=FONT_NAME,
        )

    def reset(self) -> None:
        self.asteroid_sprites.clear()
        self.asteroids_by_id.clear()

    def update(self, engine, events) -> None:
        self.player_sprite.center_x = engine.player.x
        self.player_sprite.center_y = engine.player.y
        self.player_sprite.angle = math.degrees(engine.player.angle)

        alive_ids = set()
        for a in engine.asteroids:
            alive_ids.add(a.id)
            sp = self.asteroids_by_id.get(a.id)
            if sp is None:
                sp = arcade.Sprite(self.asteroid_tex)
                sp.width = a.radius * 2
                sp.height = a.radius * 2
                self.asteroids_by_id[a.id] = sp
                self.asteroid_sprites.append(sp)
            sp.center_x = a.x
            sp.center_y = a.y
            sp.angle = math.degrees(a.angle)

        for aid in list(self.asteroids_by_id):
            if aid not in alive_ids:
                sp = self.asteroids_by_id.pop(aid)
                sp.remove_from_sprite_lists()

        self.score_text.text = f"Очки: {engine.score}"
        self.time_text.text = f"Время: {engine.survival_time:.1f} с"

    def draw(self, engine) -> None:
        for r in config.ORBIT_RADII:
            arcade.draw_circle_outline(
                config.PLANET_X,
                config.PLANET_Y,
                r,
                ORBIT_COLOR,
                2,
            )

        self.base_sprites.draw()
        self.asteroid_sprites.draw()
        self.score_text.draw()
        self.time_text.draw()
