from __future__ import annotations

import sqlite3
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from config import (
    API_CONTEXT,
    API_LIMIT,
    API_URL,
    DATABASE_PATH,
    DATA_DIR,
    DEBUT_CHECK_BUFFER_YEARS,
    DEBUT_WITHIN_YEARS,
    MAX_RETRIES,
    REQUEST_INTERVAL_SECONDS,
    TARGET_TAGS,
    USER_AGENT,
)


# 日本時間
JST = timezone(timedelta(hours=9))


def subtract_years(dt: datetime, years: int) -> datetime:
    """
    datetimeから指定年数を引く。

    2月29日など、同じ月日が存在しない場合は
    2月28日に補正する。
    """
    try:
        return dt.replace(year=dt.year - years)
    except ValueError:
        # 2月29日 -> 2月28日
        return dt.replace(
            year=dt.year - years,
            month=2,
            day=28,
        )


def to_api_datetime(dt: datetime) -> str:
    """
    APIへ渡すISO 8601形式に変換する。
    """
    return dt.isoformat(timespec="seconds")


def create_database() -> sqlite3.Connection:
    """
    SQLite DBを作成する。
    """

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)

    # APIから取得した動画
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS videos (
            content_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            start_time TEXT NOT NULL,
            view_counter INTEGER NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_videos_user_id
        ON videos(user_id)
        """
    )

    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_videos_start_time
        ON videos(start_time)
        """
    )

    # どの検索区間を取得済みか記録する
    #
    # 中断後に再実行した場合、
    # 完了済み区間を再取得しないために使用する。
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS completed_ranges (
            tag TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,

            PRIMARY KEY (
                tag,
                start_time,
                end_time
            )
        )
        """
    )

    # 今回の取得条件を記録する
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )

    conn.commit()

    return conn


class NiconicoSnapshotClient:
    """
    ニコニコ動画 スナップショット検索API v2用クライアント。
    """

    def __init__(self) -> None:
        self.session = requests.Session()

        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
            }
        )

    def request(
        self,
        params: dict[str, Any],
    ) -> dict[str, Any]:
        """
        GETリクエストを送信する。

        一時的なエラーの場合はリトライする。
        """

        last_error: Exception | None = None

        for attempt in range(1, MAX_RETRIES + 1):

            try:
                response = self.session.get(
                    API_URL,
                    params=params,
                    timeout=60,
                )

                if response.status_code == 200:
                    data = response.json()

                    time.sleep(
                        REQUEST_INTERVAL_SECONDS
                    )

                    return data

                print(
                    f"\nHTTP {response.status_code}"
                    f" - retry {attempt}/{MAX_RETRIES}"
                )

                print(
                    response.text[:500]
                )

            except requests.RequestException as exc:
                last_error = exc

                print(
                    f"\nRequest error: {exc}"
                    f" - retry {attempt}/{MAX_RETRIES}"
                )

            # 徐々に待機時間を長くする
            time.sleep(attempt * 3)

        if last_error is not None:
            raise RuntimeError(
                "APIへのアクセスに失敗しました。"
            ) from last_error

        raise RuntimeError(
            "APIへのアクセスに失敗しました。"
        )

    def get_total_count(
        self,
        tag: str,
        start: datetime,
        end: datetime,
    ) -> int:
        """
        指定タグ・期間の動画件数だけ取得する。
        """

        params = {
            "q": tag,
            "targets": "tagsExact",
            "fields": "contentId",
            "_sort": "+startTime",
            "_limit": 1,
            "_offset": 0,
            "_context": API_CONTEXT,
            "filters[startTime][gte]": (
                to_api_datetime(start)
            ),
            "filters[startTime][lt]": (
                to_api_datetime(end)
            ),
        }

        result = self.request(params)

        meta = result.get("meta")

        if not meta:
            raise RuntimeError(
                f"APIレスポンスにmetaがありません: {result}"
            )

        return int(
            meta.get("totalCount", 0)
        )

    def get_videos(
        self,
        tag: str,
        start: datetime,
        end: datetime,
        offset: int,
    ) -> list[dict[str, Any]]:
        """
        指定範囲の動画を最大100件取得する。
        """

        params = {
            "q": tag,
            "targets": "tagsExact",
            "fields": ",".join(
                [
                    "contentId",
                    "userId",
                    "viewCounter",
                    "startTime",
                ]
            ),
            "_sort": "+startTime",
            "_limit": API_LIMIT,
            "_offset": offset,
            "_context": API_CONTEXT,
            "filters[startTime][gte]": (
                to_api_datetime(start)
            ),
            "filters[startTime][lt]": (
                to_api_datetime(end)
            ),
        }

        result = self.request(params)

        return result.get("data", [])


def is_range_completed(
    conn: sqlite3.Connection,
    tag: str,
    start: datetime,
    end: datetime,
) -> bool:
    """
    指定した検索区間が取得済みか確認する。
    """

    row = conn.execute(
        """
        SELECT 1
        FROM completed_ranges
        WHERE tag = ?
          AND start_time = ?
          AND end_time = ?
        """,
        (
            tag,
            to_api_datetime(start),
            to_api_datetime(end),
        ),
    ).fetchone()

    return row is not None


def mark_range_completed(
    conn: sqlite3.Connection,
    tag: str,
    start: datetime,
    end: datetime,
) -> None:
    """
    指定区間を取得済みとして記録する。
    """

    conn.execute(
        """
        INSERT OR IGNORE
        INTO completed_ranges (
            tag,
            start_time,
            end_time
        )
        VALUES (?, ?, ?)
        """,
        (
            tag,
            to_api_datetime(start),
            to_api_datetime(end),
        ),
    )

    conn.commit()


def insert_videos(
    conn: sqlite3.Connection,
    videos: list[dict[str, Any]],
) -> int:
    """
    動画をDBへ保存する。

    「ボカロ」と「VOCALOID」の両方に一致した動画も
    content_idを主キーとしているため重複しない。

    userIdがない動画は今回の
    「投稿者単位の分析」ができないため除外する。
    """

    rows = []

    for video in videos:

        content_id = video.get("contentId")
        user_id = video.get("userId")
        start_time = video.get("startTime")
        view_counter = video.get(
            "viewCounter"
        )

        if content_id is None:
            continue

        if user_id is None:
            continue

        if start_time is None:
            continue

        if view_counter is None:
            continue

        rows.append(
            (
                str(content_id),
                str(user_id),
                str(start_time),
                int(view_counter),
            )
        )

    if not rows:
        return 0

    conn.executemany(
        """
        INSERT INTO videos (
            content_id,
            user_id,
            start_time,
            view_counter
        )
        VALUES (?, ?, ?, ?)

        ON CONFLICT(content_id)
        DO UPDATE SET
            user_id = excluded.user_id,
            start_time = excluded.start_time,
            view_counter = excluded.view_counter
        """,
        rows,
    )

    conn.commit()

    return len(rows)


def fetch_range(
    client: NiconicoSnapshotClient,
    conn: sqlite3.Connection,
    tag: str,
    start: datetime,
    end: datetime,
    depth: int = 0,
) -> None:
    """
    指定期間のデータを取得する。

    APIのoffset上限を超える可能性がある場合、
    日時範囲を自動的に半分へ分割する。
    """

    indent = "  " * depth

    if is_range_completed(
        conn,
        tag,
        start,
        end,
    ):
        print(
            f"{indent}"
            f"skip: {tag} "
            f"{start.date()} - {end.date()}"
        )

        return

    total_count = client.get_total_count(
        tag,
        start,
        end,
    )

    print(
        f"{indent}"
        f"{tag}: "
        f"{start.date()} - {end.date()} "
        f"({total_count:,} videos)"
    )

    if total_count == 0:

        mark_range_completed(
            conn,
            tag,
            start,
            end,
        )

        return

    # offsetの最大値が100,000なので、
    # 100,000件を超える範囲は分割する。
    #
    # 少し余裕を持って99,000件以上なら分割する。
    if total_count >= 99_000:

        middle = start + (end - start) / 2

        # 非常に狭い期間で大量投稿があるなど、
        # これ以上安全に分割できない場合
        if middle <= start or middle >= end:
            raise RuntimeError(
                "検索期間をこれ以上分割できません。"
            )

        print(
            f"{indent}"
            "検索件数が多いため期間を分割します。"
        )

        fetch_range(
            client,
            conn,
            tag,
            start,
            middle,
            depth + 1,
        )

        fetch_range(
            client,
            conn,
            tag,
            middle,
            end,
            depth + 1,
        )

        # 子区間が完了したので
        # 親区間も完了済みとして記録する。
        mark_range_completed(
            conn,
            tag,
            start,
            end,
        )

        return

    offset = 0

    while offset < total_count:

        videos = client.get_videos(
            tag,
            start,
            end,
            offset,
        )

        if not videos:
            raise RuntimeError(
                "\n検索結果が途中で空になりました。\n"
                f"tag={tag}\n"
                f"start={start}\n"
                f"end={end}\n"
                f"offset={offset}\n"
            )

        insert_videos(
            conn,
            videos,
        )

        offset += len(videos)

        print(
            f"\r{indent}"
            f"  {min(offset, total_count):,}"
            f" / {total_count:,}",
            end="",
            flush=True,
        )

    print()

    mark_range_completed(
        conn,
        tag,
        start,
        end,
    )


def save_metadata(
    conn: sqlite3.Connection,
    search_start: datetime,
    search_end: datetime,
    debut_cutoff: datetime,
) -> None:
    """
    今回の取得条件をmetadataテーブルへ保存する。
    """

    values = {
        "search_start": (
            to_api_datetime(search_start)
        ),
        "search_end": (
            to_api_datetime(search_end)
        ),
        "debut_cutoff": (
            to_api_datetime(debut_cutoff)
        ),
        "debut_within_years": (
            str(DEBUT_WITHIN_YEARS)
        ),
        "debut_check_buffer_years": (
            str(DEBUT_CHECK_BUFFER_YEARS)
        ),
        "target_tags": ",".join(
            TARGET_TAGS
        ),
        "fetched_at": (
            datetime.now(JST).isoformat(
                timespec="seconds"
            )
        ),
    }

    for key, value in values.items():

        conn.execute(
            """
            INSERT INTO metadata (
                key,
                value
            )
            VALUES (?, ?)

            ON CONFLICT(key)
            DO UPDATE SET
                value = excluded.value
            """,
            (
                key,
                value,
            ),
        )

    conn.commit()


def print_database_summary(
    conn: sqlite3.Connection,
) -> None:
    """
    DBの簡単な件数を表示する。
    """

    video_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM videos
        """
    ).fetchone()[0]

    creator_count = conn.execute(
        """
        SELECT COUNT(DISTINCT user_id)
        FROM videos
        """
    ).fetchone()[0]

    print()
    print("=" * 60)
    print("取得結果")
    print("=" * 60)
    print(
        f"動画数:   {video_count:,}"
    )
    print(
        f"投稿者数: {creator_count:,}"
    )
    print(
        f"DB:       {DATABASE_PATH}"
    )


def main() -> None:

    now = datetime.now(JST)

    debut_cutoff = subtract_years(
        now,
        DEBUT_WITHIN_YEARS,
    )

    search_start = subtract_years(
        debut_cutoff,
        DEBUT_CHECK_BUFFER_YEARS,
    )

    search_end = now

    print("=" * 60)
    print(
        "ニコニコ ボカロ動画データ取得"
    )
    print("=" * 60)

    print(
        f"現在日時: "
        f"{now.isoformat(timespec='seconds')}"
    )

    print(
        f"集計対象:"
        f" 過去{DEBUT_WITHIN_YEARS}年以内"
        f"にデビューしたP"
    )

    print(
        f"初投稿確認:"
        f" さらに"
        f"{DEBUT_CHECK_BUFFER_YEARS}年"
        f"遡る"
    )

    print(
        f"取得開始日: "
        f"{search_start.date()}"
    )

    print(
        f"集計開始日: "
        f"{debut_cutoff.date()}"
    )

    print(
        f"取得終了日: "
        f"{search_end.date()}"
    )

    print(
        f"対象タグ: "
        f"{', '.join(TARGET_TAGS)}"
    )

    print()

    conn = create_database()

    client = NiconicoSnapshotClient()

    try:

        # タグごとに検索する。
        #
        # 同じ動画が両方のタグ検索に現れても、
        # content_idで重複排除される。
        for tag in TARGET_TAGS:

            print()
            print("-" * 60)
            print(
                f"タグ: {tag}"
            )
            print("-" * 60)

            fetch_range(
                client,
                conn,
                tag,
                search_start,
                search_end,
            )

        save_metadata(
            conn,
            search_start,
            search_end,
            debut_cutoff,
        )

        print_database_summary(
            conn
        )

    finally:
        conn.close()


if __name__ == "__main__":
    main()