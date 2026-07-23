from __future__ import annotations

import yaml

from src.api.niconico import NiconicoClient
from src.service.collector import Collector
from src.io.excel import ExcelStorage


def load_config(path: str = "config/config.yml") -> dict:
    """
    設定ファイルを読み込む
    """

    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> None:

    config = load_config()

    storage = ExcelStorage(config)

    client = NiconicoClient(
        endpoint=config["api"]["endpoint"],
        user_agent=config["api"]["user_agent"],
        timeout=config["api"]["timeout"],
        retry=config["api"]["retry"],
    )

    collector = Collector(
        config=config,
        storage=storage,
        client=client,
    )

    collector.run()


if __name__ == "__main__":
    main()