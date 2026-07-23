from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True, slots=True)
class SearchQuery:
    """
    ニコニコ動画検索条件
    """

    # 対象タグ
    tags: list[str] = field(default_factory=list)

    # 除外タグ
    exclude_tags: list[str] = field(default_factory=list)

    # タグ一致条件
    # OR / AND
    match_mode: str = "OR"

    # 投稿日範囲
    start_date: date | None = None
    end_date: date | None = None

    # ソート対象
    sort: str = "startTime"

    # asc / desc
    order: str = "desc"

    # API取得件数（1ページあたり）
    limit: int = 100

    def __post_init__(self) -> None:
        """
        パラメータチェック
        """

        if self.match_mode not in ("OR", "AND"):
            raise ValueError(
                "match_mode は 'OR' または 'AND' を指定してください。"
            )

        if self.order not in ("asc", "desc"):
            raise ValueError(
                "order は 'asc' または 'desc' を指定してください。"
            )

        if not (1 <= self.limit <= 100):
            raise ValueError(
                "limit は1～100を指定してください。"
            )

        if (
            self.start_date
            and self.end_date
            and self.start_date > self.end_date
        ):
            raise ValueError(
                "start_date は end_date より前である必要があります。"
            )