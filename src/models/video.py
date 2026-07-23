from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Video:
    """ニコニコ動画情報"""

    # 投稿者
    user_id: int
    owner_name: str = ""

    # 動画
    content_id: str = ""
    title: str = ""
    description: str = ""

    # 投稿日時
    registered_at: str = ""

    # タグ
    tags: list[str] = field(default_factory=list)

    # 検索対象タグのうち一致したもの
    matched_tags: list[str] = field(default_factory=list)

    # 統計情報
    view_counter: int = 0
    comment_counter: int = 0
    mylist_counter: int = 0
    like_counter: int = 0

    # 動画長(秒)
    duration: int = 0

    @property
    def url(self) -> str:
        """動画URL"""

        return f"https://www.nicovideo.jp/watch/{self.content_id}"

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> "Video":
        """
        スナップショットAPIのJSONからVideoを生成
        """

        tags = data.get("tags", "")

        if isinstance(tags, str):
            tags = tags.split()

        return cls(
            user_id=int(data.get("userId", 0)),
            content_id=data.get("contentId", ""),
            title=data.get("title", ""),
            description=data.get("description", ""),
            registered_at=data.get("startTime", ""),
            tags=tags,
            view_counter=int(data.get("viewCounter", 0)),
            comment_counter=int(data.get("commentCounter", 0)),
            mylist_counter=int(data.get("mylistCounter", 0)),
            like_counter=int(data.get("likeCounter", 0)),
            duration=int(data.get("lengthSeconds", 0)),
        )

    def to_excel_row(self) -> dict:
        """
        Excel出力用dictへ変換
        """

        return {
            "user_id": self.user_id,
            "owner_name": self.owner_name,
            "content_id": self.content_id,
            "title": self.title,
            "registered_at": self.registered_at,
            "matched_tags": ", ".join(self.matched_tags),
            "tags": ", ".join(self.tags),
            "view_counter": self.view_counter,
            "comment_counter": self.comment_counter,
            "mylist_counter": self.mylist_counter,
            "like_counter": self.like_counter,
            "duration": self.duration,
            "url": self.url,
        }