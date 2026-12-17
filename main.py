import arcade

import config
from database import RecordsDB
from views import StartView


def main() -> None:
    window = arcade.Window(
        config.SCREEN_WIDTH,
        config.SCREEN_HEIGHT,
        config.SCREEN_TITLE,
    )
    db = RecordsDB()
    window.show_view(StartView(db))
    arcade.run()


if __name__ == "__main__":
    main()
