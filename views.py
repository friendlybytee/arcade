import arcade

import config
from database import RecordsDB
from game_engine import GameEngine
from renderer import BG_COLOR, FONT_NAME, GameRenderer, format_time

BTN_COLOR = (34, 42, 74)
BTN_ACTIVE_COLOR = (58, 76, 128)
BTN_BORDER_COLOR = (130, 155, 220)
OVERLAY_COLOR = (5, 7, 16, 175)
HEADER_COLOR = (160, 185, 240)
DIVIDER_COLOR = (70, 85, 130)
TOP_COLOR = (120, 230, 160)


class Button:
    def __init__(self, label: str, x: float, y: float, w: float, h: float, action) -> None:
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.action = action
        self.text = arcade.Text(
            label,
            x,
            y,
            arcade.color.WHITE,
            20,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )

    def hit(self, mx: float, my: float) -> bool:
        left = self.x - self.w / 2
        bottom = self.y - self.h / 2
        return left <= mx <= left + self.w and bottom <= my <= bottom + self.h

    def draw(self, selected: bool = False) -> None:
        left = self.x - self.w / 2
        bottom = self.y - self.h / 2
        fill = BTN_ACTIVE_COLOR if selected else BTN_COLOR
        arcade.draw_lbwh_rectangle_filled(left, bottom, self.w, self.h, fill)
        arcade.draw_lbwh_rectangle_outline(left, bottom, self.w, self.h, BTN_BORDER_COLOR, 2)
        self.text.draw()


class MenuBaseView(arcade.View):
    def __init__(self) -> None:
        super().__init__()
        self.buttons: list[Button] = []
        self.selected = 0

    def draw_buttons(self) -> None:
        for i, btn in enumerate(self.buttons):
            btn.draw(i == self.selected)

    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float) -> None:
        for i, btn in enumerate(self.buttons):
            if btn.hit(x, y):
                self.selected = i
                return

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int) -> None:
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        for btn in self.buttons:
            if btn.hit(x, y):
                btn.action()
                return

    def handle_menu_keys(self, key: int) -> bool:
        if not self.buttons:
            return False
        if key in (arcade.key.UP, arcade.key.W):
            self.selected = (self.selected - 1) % len(self.buttons)
            return True
        if key in (arcade.key.DOWN, arcade.key.S):
            self.selected = (self.selected + 1) % len(self.buttons)
            return True
        if key in (arcade.key.ENTER, arcade.key.RETURN):
            self.buttons[self.selected].action()
            return True
        return False


class StartView(MenuBaseView):
    def __init__(self, db: RecordsDB) -> None:
        super().__init__()
        self.db = db
        cx = config.SCREEN_WIDTH / 2
        cy = config.SCREEN_HEIGHT / 2
        self.title = arcade.Text(
            config.SCREEN_TITLE,
            cx,
            cy + 160,
            arcade.color.WHITE,
            42,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )
        self.buttons = [
            Button("Играть", cx, cy + 30, 260, 54, self.start_game),
            Button("Рекорды", cx, cy - 45, 260, 54, self.open_records),
            Button("Выход", cx, cy - 120, 260, 54, self.exit_game),
        ]

    def on_show_view(self) -> None:
        self.window.background_color = BG_COLOR

    def start_game(self) -> None:
        self.window.show_view(GameView(self.db))

    def open_records(self) -> None:
        self.window.show_view(RecordsView(self.db))

    def exit_game(self) -> None:
        self.window.close()

    def on_draw(self) -> None:
        self.clear()
        self.title.draw()
        self.draw_buttons()

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key == arcade.key.SPACE:
            self.buttons[self.selected].action()
            return
        self.handle_menu_keys(key)


class GameView(arcade.View):
    def __init__(self, db: RecordsDB) -> None:
        super().__init__()
        self.db = db
        self.engine = GameEngine()
        self.renderer = GameRenderer()
        self.renderer.update(self.engine, [])

    def on_show_view(self) -> None:
        self.window.background_color = self.renderer.bg_color

    def on_update(self, delta_time: float) -> None:
        events = self.engine.update(delta_time)
        self.renderer.update(self.engine, events)
        if self.engine.state == "game_over":
            self.window.show_view(
                GameOverView(self.db, self.engine.score, self.engine.survival_time)
            )

    def on_draw(self) -> None:
        self.clear()
        self.renderer.draw(self.engine)

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key in (arcade.key.W, arcade.key.UP):
            self.engine.move_out()
        elif key in (arcade.key.S, arcade.key.DOWN):
            self.engine.move_in()
        elif key in (arcade.key.ESCAPE, arcade.key.P):
            self.engine.toggle_pause()
            self.window.show_view(PauseView(self, self.db))


class PauseView(MenuBaseView):
    def __init__(self, game_view: GameView, db: RecordsDB) -> None:
        super().__init__()
        self.game_view = game_view
        self.db = db
        cx = config.SCREEN_WIDTH / 2
        cy = config.SCREEN_HEIGHT / 2
        self.title = arcade.Text(
            "Пауза",
            cx,
            cy + 120,
            arcade.color.WHITE,
            38,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )
        self.buttons = [
            Button("Продолжить", cx, cy + 15, 260, 54, self.resume_game),
            Button("В меню", cx, cy - 60, 260, 54, self.to_menu),
        ]

    def resume_game(self) -> None:
        self.game_view.engine.toggle_pause()
        self.window.show_view(self.game_view)

    def to_menu(self) -> None:
        self.window.show_view(StartView(self.db))

    def on_draw(self) -> None:
        self.clear()
        self.game_view.renderer.draw(self.game_view.engine)
        arcade.draw_lbwh_rectangle_filled(
            0, 0, config.SCREEN_WIDTH, config.SCREEN_HEIGHT, OVERLAY_COLOR
        )
        self.title.draw()
        self.draw_buttons()

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key in (arcade.key.ESCAPE, arcade.key.P):
            self.resume_game()
            return
        self.handle_menu_keys(key)


class GameOverView(MenuBaseView):
    def __init__(self, db: RecordsDB, score: int, survival_time: float) -> None:
        super().__init__()
        self.db = db
        prev_best = self.db.get_best_score()
        in_top = self.db.save_record(score, survival_time)
        best_score = self.db.get_best_score()
        is_new_best = score > prev_best

        cx = config.SCREEN_WIDTH / 2
        cy = config.SCREEN_HEIGHT / 2
        self.title = arcade.Text(
            "Игра окончена",
            cx,
            cy + 205,
            arcade.color.WHITE,
            38,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )

        badge_text = ""
        badge_color = TOP_COLOR
        if is_new_best:
            badge_text = "Новый рекорд!"
            badge_color = arcade.color.GOLD
        elif in_top:
            badge_text = f"Результат попал в топ-{config.MAX_RECORDS}!"

        self.badge = arcade.Text(
            badge_text,
            cx,
            cy + 152,
            badge_color,
            22,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )

        self.stats = [
            arcade.Text(
                f"Очки: {score}",
                cx,
                cy + 102,
                arcade.color.WHITE,
                22,
                font_name=FONT_NAME,
                anchor_x="center",
                anchor_y="center",
            ),
            arcade.Text(
                f"Время: {format_time(survival_time)}",
                cx,
                cy + 64,
                arcade.color.WHITE,
                22,
                font_name=FONT_NAME,
                anchor_x="center",
                anchor_y="center",
            ),
            arcade.Text(
                f"Лучший результат: {best_score}",
                cx,
                cy + 26,
                arcade.color.GOLD,
                22,
                font_name=FONT_NAME,
                anchor_x="center",
                anchor_y="center",
            ),
        ]
        self.hint = arcade.Text(
            "Space / R — начать заново",
            cx,
            cy - 185,
            arcade.color.LIGHT_GRAY,
            16,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )
        self.buttons = [
            Button("Играть снова", cx, cy - 55, 260, 54, self.restart_game),
            Button("В меню", cx, cy - 125, 260, 54, self.to_menu),
        ]

    def on_show_view(self) -> None:
        self.window.background_color = BG_COLOR

    def restart_game(self) -> None:
        self.window.show_view(GameView(self.db))

    def to_menu(self) -> None:
        self.window.show_view(StartView(self.db))

    def on_draw(self) -> None:
        self.clear()
        self.title.draw()
        if self.badge.text:
            self.badge.draw()
        for item in self.stats:
            item.draw()
        self.draw_buttons()
        self.hint.draw()

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key in (arcade.key.SPACE, arcade.key.R):
            self.restart_game()
            return
        if key == arcade.key.ESCAPE:
            self.to_menu()
            return
        self.handle_menu_keys(key)


class RecordsView(MenuBaseView):
    def __init__(self, db: RecordsDB) -> None:
        super().__init__()
        self.db = db
        cx = config.SCREEN_WIDTH / 2
        self.title = arcade.Text(
            f"Топ-{config.MAX_RECORDS} рекордов",
            cx,
            config.SCREEN_HEIGHT - 50,
            arcade.color.WHITE,
            34,
            font_name=FONT_NAME,
            anchor_x="center",
            anchor_y="center",
        )
        self.col_x = (170, 270, 440, 620)
        self.header_y = config.SCREEN_HEIGHT - 102
        self.headers = [
            arcade.Text(
                label,
                x,
                self.header_y,
                HEADER_COLOR,
                16,
                font_name=FONT_NAME,
                anchor_y="center",
            )
            for label, x in zip(("№", "Очки", "Время", "Дата и время"), self.col_x)
        ]

        records = self.db.get_top_records(config.MAX_RECORDS)
        self.has_records = bool(records)
        self.rows: list[arcade.Text] = []
        if not records:
            self.rows.append(
                arcade.Text(
                    "Рекордов пока нет",
                    cx,
                    config.SCREEN_HEIGHT / 2 + 20,
                    arcade.color.LIGHT_GRAY,
                    22,
                    font_name=FONT_NAME,
                    anchor_x="center",
                    anchor_y="center",
                )
            )
        else:
            start_y = config.SCREEN_HEIGHT - 140
            for i, rec in enumerate(records, start=1):
                y = start_y - (i - 1) * 27
                color = arcade.color.GOLD if i == 1 else arcade.color.WHITE
                values = (
                    f"{i}.",
                    str(rec.score),
                    format_time(rec.survival_time),
                    rec.created_at,
                )
                for val, x in zip(values, self.col_x):
                    self.rows.append(
                        arcade.Text(
                            val,
                            x,
                            y,
                            color,
                            15,
                            font_name=FONT_NAME,
                            anchor_y="center",
                        )
                    )
        self.buttons = [
            Button("В меню", cx, 60, 240, 50, self.to_menu),
        ]

    def on_show_view(self) -> None:
        self.window.background_color = BG_COLOR

    def to_menu(self) -> None:
        self.window.show_view(StartView(self.db))

    def on_draw(self) -> None:
        self.clear()
        self.title.draw()
        if self.has_records:
            for h in self.headers:
                h.draw()
            arcade.draw_line(
                155,
                self.header_y - 16,
                config.SCREEN_WIDTH - 155,
                self.header_y - 16,
                DIVIDER_COLOR,
                1,
            )
        for row in self.rows:
            row.draw()
        self.draw_buttons()

    def on_key_press(self, key: int, modifiers: int) -> None:
        if key == arcade.key.ESCAPE:
            self.to_menu()
            return
        self.handle_menu_keys(key)
