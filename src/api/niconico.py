from __future__ import annotations

import time
from typing import Any

import requests

from src.models.search_query import SearchQuery
from src.models.video import Video


class NiconicoClient:
    """
    ニコニコ動画 スナップショット検索API クライアント
    """

    def __init__(
        self,
        endpoint: str,
        user_agent: str,
        timeout: int = 30,
        retry: int = 3,
    ) -> None:

        self.endpoint = endpoint
        self.timeout = timeout
        self.retry = retry

        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent,
            }
        )

    # ---------------------------------------------------------
    # Public
    # ---------------------------------------------------------

    def search(
        self,
        query: SearchQuery,
    ) -> list[Video]:

        videos: list[Video] = []

        offset = 0

        while True:

            params = self._build_params(
                query=query,
                offset=offset,
            )

            response = self._request(params)

            items = self._parse_response(response)

            if not items:
                break

            videos.extend(
                Video.from_api(item)
                for item in items
            )

            if len(items) < query.limit:
                break

            offset += query.limit

        return videos

    # ---------------------------------------------------------
    # Private
    # ---------------------------------------------------------

    def _request(
        self,
        params: dict[str, Any],
    ) -> dict:

        last_error = None

        for _ in range(self.retry):

            try:

                response = self.session.get(
                    self.endpoint,
                    params=params,
                    timeout=self.timeout,
                )

                #print(response.url)

                if response.status_code != 200:
                    print(response.status_code)
                    print(response.text)

                response.raise_for_status()

                return response.json()

            except requests.RequestException as e:

                last_error = e
                time.sleep(1)

        raise RuntimeError(last_error)

    def _parse_response(
        self,
        response: dict,
    ) -> list[dict]:

        return response.get("data", [])

    def _build_params(
        self,
        query: SearchQuery,
        offset: int,
    ) -> dict[str, Any]:

        params: dict[str, Any] = {

            "_context": "niconico-festival-tools",

            "_sort": (
                "-startTime"
                if query.order == "desc"
                else "startTime"
            ),

            "_offset": offset,

            "_limit": query.limit,

            "fields": ",".join(
                [
                    "contentId",
                    "title",
                    "description",
                    "tags",
                    "userId",
                    "startTime",
                    "viewCounter",
                    "commentCounter",
                    "mylistCounter",
                    "likeCounter",
                    "lengthSeconds",
                ]
            ),
        }

        # -------------------------
        # タグ検索
        # -------------------------

        if query.tags:

            operator = (
                " OR "
                if query.match_mode == "OR"
                else " "
            )

            params["q"] = operator.join(query.tags)

            params["targets"] = "tagsExact"

        # -------------------------
        # 投稿日
        # -------------------------

        if query.start_date:

            params["filters[startTime][gte]"] = (
                f"{query.start_date}T00:00:00+09:00"
            )

        if query.end_date:

            params["filters[startTime][lte]"] = (
                f"{query.end_date}T23:59:59+09:00"
            )

        return params