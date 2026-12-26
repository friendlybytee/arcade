import math

import arcade

import config

BG_COLOR = (10, 12, 26)
ORBIT_COLOR = (70, 85, 130)
PLANET_COLOR = (75, 135, 220, 255)
PLAYER_COLOR = (255, 220, 90, 255)
ASTEROID_COLOR = (175, 115, 95, 255)
STAR_COLOR = (255, 235, 80, 255)
SHIELD_COLOR = (80, 220, 255, 255)
SHIELD_RING_COLOR = (80, 225, 255)
SHIELD_OFF_COLOR = (120, 130, 150)
BAR_BG_COLOR = (40, 48, 80)
BAR_FILL_COLOR = (255, 210, 60)
TEXT_COLOR = arcade.color.WHITE
FONT_NAME = "Arial"


def format_time(seconds: float) -> str:
    mins = int(seconds) // 60
    secs = seconds % 60
    return f"{mins:02d}:{secs:04.1f}"


class GameRenderer:
    def __init__(self) -> None:
        self.bg_color = BG_COLOR
        self.base_sprites = arcade.SpriteList()
        self.asteroid_sprites = arcade.SpriteList()
        self.star_sprites = arcade.SpriteList()
        self.shield_sprites = arcade.SpriteList()
        self.asteroids_by_id: dict[int, arcade.Sprite] = {}
        self.stars_by_id: dict[int, arcade.Sprite] = {}
        self.shields_by_id: dict[int, arcade.Sprite] = {}

        planet_tex = arcade.make_circle_texture(int(config.PLANET_RADIUS * 2), PLANET_COLOR)
        self.planet_sprite = arcade.Sprite(planet_tex)
        self.planet_sprite.center_x = config.PLANET_X
        self.planet_sprite.center_y = config.PLANET_Y
        self.base_sprites.append(self.planet_sprite)

        player_tex = arcade.make_circle_texture(int(config.PLAYER_RADIUS * 2), PLAYER_COLOR)
        self.player_sprite = arcade.Sprite(player_tex)
        self.base_sprites.append(self.player_sprite)

        self.asteroid_tex = arcade.make_circle_texture(64, ASTEROID_COLOR)
        self.star_tex = arcade.make_circle_texture(32, STAR_COLOR)
        self.shield_tex = arcade.make_circle_texture(36, SHIELD_COLOR)

        top = config.SCREEN_HEIGHT
        self.score_text = arcade.Text(
            "Очки: 0",
            20,
            top - 36,
            TEXT_COLOR,
            20,
            font_name=FONT_NAME,
        )
        self.time_text = arcade.Text(
            "Время: 00:00.0",
            20,
            top - 66,
            TEXT_COLOR,
            18,
            font_name=FONT_NAME,
        )
        self.mult_text = arcade.Text(
            "Множитель: x1",
            20,
            top - 98,
            TEXT_COLOR,
            18,
            font_name=FONT_NAME,
        )
        self.shield_text = arcade.Text(
            "Щит: нет",
            config.SCREEN_WIDTH - 20,
            top - 36,
            SHIELD_OFF_COLOR,
            18,
            font_name=FONT_NAME,
            anchor_x="right",
        )

    def reset(self) -> None:
        self.asteroid_sprites.clear()
        self.asteroids_by_id.clear()
        self.star_sprites.clear()
        self.stars_by_id.clear()
        self.shield_sprites.clear()
        self.shields_by_id.clear()

    def _sync_sprites(
        self,
        items,
        by_id: dict[int, arcade.Sprite],
        sprite_list: arcade.SpriteList,
        tex: arcade.Texture,
    ) -> None:
        alive_ids = set()
        for item in items:
            alive_ids.add(item.id)
            sp = by_id.get(item.id)
            if sp is None:
                sp = arcade.Sprite(tex)
                sp.width = item.radius * 2
                sp.height = item.radius * 2
                by_id[item.id] = sp
                sprite_list.append(sp)
            sp.center_x = item.x
            sp.center_y = item.y
            sp.angle = math.degrees(item.angle)

        for oid in list(by_id):
            if oid not in alive_ids:
                sp = by_id.pop(oid)
                sp.remove_from_sprite_lists()

    def update(self, engine, events) -> None:
        p = engine.player
        self.player_sprite.center_x = p.x
        self.player_sprite.center_y = p.y
        self.player_sprite.angle = math.degrees(p.angle)

        if p.invulnerable_timer > 0.0:
            blink = int(p.invulnerable_timer * 14) % 2 == 0
            self.player_sprite.alpha = 80 if blink else 255
        else:
            self.player_sprite.alpha = 255

        self._sync_sprites(
            engine.asteroids, self.asteroids_by_id, self.asteroid_sprites, self.asteroid_tex
        )
        self._sync_sprites(
            engine.stars, self.stars_by_id, self.star_sprites, self.star_tex
        )
        self._sync_sprites(
            engine.shields, self.shields_by_id, self.shield_sprites, self.shield_tex
        )

        self.score_text.text = f"Очки: {engine.score}"
        self.time_text.text = f"Время: {format_time(engine.survival_time)}"
        self.mult_text.text = f"Множитель: x{engine.multiplier}"
        self.mult_text.color = (
            arcade.color.GOLD if engine.multiplier > config.MULTIPLIER_MIN else TEXT_COLOR
        )
        if p.has_shield:
            self.shield_text.text = "Щит: активен"
            self.shield_text.color = SHIELD_RING_COLOR
        else:
            self.shield_text.text = "Щит: нет"
            self.shield_text.color = SHIELD_OFF_COLOR

    def draw(self, engine) -> None:
        for r in config.ORBIT_RADII:
            arcade.draw_circle_outline(
                config.PLANET_X,
                config.PLANET_Y,
                r,
                ORBIT_COLOR,
                2,
            )

        self.star_sprites.draw()
        self.shield_sprites.draw()
        for sh in engine.shields:
            arcade.draw_circle_outline(sh.x, sh.y, sh.radius + 4, SHIELD_RING_COLOR, 2)

        self.base_sprites.draw()
        if engine.player.has_shield:
            arcade.draw_circle_outline(
                engine.player.x,
                engine.player.y,
                engine.player.radius + 7,
                SHIELD_RING_COLOR,
                3,
            )

        self.asteroid_sprites.draw()
        self.score_text.draw()
        self.time_text.draw()
        self.mult_text.draw()

        bar_x = 20
        bar_y = config.SCREEN_HEIGHT - 114
        bar_w = 150
        bar_h = 8
        ratio = max(0.0, min(1.0, engine.multiplier_timer / config.MULTIPLIER_WINDOW))
        arcade.draw_lbwh_rectangle_filled(bar_x, bar_y, bar_w, bar_h, BAR_BG_COLOR)
        if ratio > 0.0:
            arcade.draw_lbwh_rectangle_filled(bar_x, bar_y, bar_w * ratio, bar_h, BAR_FILL_COLOR)

        icon_x = config.SCREEN_WIDTH - 165
        icon_y = config.SCREEN_HEIGHT - 28
        if engine.player.has_shield:
            arcade.draw_circle_filled(icon_x, icon_y, 8, SHIELD_RING_COLOR)
        else:
            arcade.draw_circle_outline(icon_x, icon_y, 8, SHIELD_OFF_COLOR, 2)
        self.shield_text.draw()
