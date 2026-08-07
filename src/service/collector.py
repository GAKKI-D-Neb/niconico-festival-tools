from __future__ import annotations

from typing import Any

from src.api.niconico import NiconicoClient
from src.models.search_query import SearchQuery
from src.models.video import Video
from src.io.excel import ExcelStorage


class Collector:
    """
    動画収集サービス
    """

    def __init__(
        self,
        config: dict[str, Any],
        storage: ExcelStorage,
        client: NiconicoClient,
    ) -> None:

        self.config = config
        self.storage = storage
        self.client = client

    # ---------------------------------------------------------
    # Public
    # ---------------------------------------------------------

    def run(self) -> list[Video]:
        """
        動画収集を実行
        """

        users = self.storage.load_users()

        videos = self.client.search(
            self._create_query()
        )

        print(f"取得件数 : {len(videos)}")

        videos = self._filter(
            videos,
            users,
        )

        videos = self._remove_duplicates(videos)

        videos = self._sort(
            videos,
            users,
        )

        self.storage.save_videos(videos)

        print(f"出力件数 : {len(videos)}")

        return videos

    # ---------------------------------------------------------
    # Private
    # ---------------------------------------------------------

    def _create_query(self) -> SearchQuery:

        search = self.config["search"]

        return SearchQuery(
            tags=search["tags"],
            exclude_tags=search["exclude_tags"],
            match_mode=search["match_mode"],
            start_date=search["start_date"],
            end_date=search["end_date"],
            limit=self.config["api"]["limit"],
        )

    def _filter(
        self,
        videos: list[Video],
        users: dict[int, str],
    ) -> list[Video]:
        """
        投稿者・タグで絞り込む
        """

        search = self.config["search"]

        target_tags = set(search.get("tags") or [])
        excluded_tags = set(search.get("exclude_tags") or [])

        result: list[Video] = []

        for video in videos:

            # 投稿者で絞り込み
            if video.user_id not in users:
                continue

            video.owner_name = users[video.user_id]

            tags = set(video.tags)

            matched_tags = sorted(
                tags & target_tags
            )

            if not matched_tags:
                continue

            if tags & excluded_tags:
                continue

            video.matched_tags = matched_tags

            result.append(video)

        return result

    def _remove_duplicates(
        self,
        videos: list[Video],
    ) -> list[Video]:

        if not self.config["options"]["remove_duplicates"]:
            return videos

        unique: dict[str, Video] = {}

        for video in videos:
            unique[video.content_id] = video

        return list(unique.values())

    def _sort(
        self,
        videos: list[Video],
        users: dict[int, str],
    ) -> list[Video]:

        user_order = {
            user_id: index
            for index, user_id in enumerate(users.keys())
        }

        return sorted(
            videos,
            key=lambda x: (
                user_order.get(x.user_id, 999999999),
                x.registered_at,
            ),
        )