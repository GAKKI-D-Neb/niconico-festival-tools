from __future__ import annotations

import csv
import math
import sqlite3
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np

from config import (
    CREATOR_CSV_PATH,
    DATABASE_PATH,
    DEBUT_WITHIN_YEARS,
    FIGURE_DPI,
    HISTOGRAM_BINS,
    HISTOGRAM_PATH,
    OUTPUT_DIR,
    STATISTIC,
    TOP_N,
)


JST = timezone(timedelta(hours=9))


# ============================================================
# グラフ表示設定
# ============================================================

# 日本語フォント候補
#
# Meiryo が利用できる環境では Meiryo を優先します。
# macOSでは通常 Meiryo が入っていないため、
# Yu Gothic / Hiragino Sans などへフォールバックします。
FONT_CANDIDATES = [
    "Meiryo",
    "Yu Gothic",
    "YuGothic",
    "Hiragino Sans",
    "Hiragino Kaku Gothic ProN",
    "Noto Sans CJK JP",
    "Noto Sans JP",
]

# タイトル
TITLE_FONT_SIZE = 20

# 軸ラベル
AXIS_LABEL_FONT_SIZE = 16

# 目盛り
TICK_LABEL_FONT_SIZE = 13

# 0再生の注記
ZERO_NOTE_FONT_SIZE = 10


def setup_japanese_font() -> str | None:
    """
    利用可能な日本語フォントを探し、
    matplotlibのデフォルトフォントに設定する。
    """

    installed_fonts = {
        font.name
        for font in fm.fontManager.ttflist
    }

    for font_name in FONT_CANDIDATES:
        if font_name in installed_fonts:
            plt.rcParams["font.family"] = font_name

            print(
                f"使用フォント: {font_name}"
            )

            return font_name

    print(
        "警告: 指定した日本語フォントが見つかりませんでした。"
    )
    print(
        "matplotlibのデフォルトフォントを使用します。"
    )

    return None


def subtract_years(
    dt: datetime,
    years: int,
) -> datetime:
    """
    datetimeから指定年数を引く。
    """

    try:
        return dt.replace(
            year=dt.year - years
        )

    except ValueError:
        return dt.replace(
            year=dt.year - years,
            month=2,
            day=28,
        )


def parse_datetime(
    value: str,
) -> datetime:
    """
    ISO 8601形式の日時をdatetimeへ変換する。
    """

    value = value.replace(
        "Z",
        "+00:00",
    )

    return datetime.fromisoformat(value)


def validate_config() -> None:
    """
    設定値をチェックする。
    """

    if TOP_N <= 0:
        raise ValueError(
            "TOP_N は1以上にしてください。"
        )

    if STATISTIC not in {
        "mean",
        "median",
    }:
        raise ValueError(
            'STATISTIC は "mean" または '
            '"median" にしてください。'
        )


def read_metadata(
    conn: sqlite3.Connection,
) -> dict[str, str]:
    """
    fetch時のmetadataを取得する。
    """

    try:
        rows = conn.execute(
            """
            SELECT key, value
            FROM metadata
            """
        ).fetchall()

    except sqlite3.OperationalError:
        return {}

    return {
        key: value
        for key, value in rows
    }


def determine_debut_cutoff(
    metadata: dict[str, str],
) -> datetime:
    """
    集計対象となるデビュー日の境界を決める。
    """

    now = datetime.now(JST)

    return subtract_years(
        now,
        DEBUT_WITHIN_YEARS,
    )


def validate_database_range(
    metadata: dict[str, str],
    debut_cutoff: datetime,
) -> None:
    """
    DBに必要な期間のデータが存在するか確認する。
    """

    search_start_text = metadata.get(
        "search_start"
    )

    if search_start_text is None:
        print(
            "警告: DBに取得期間情報がありません。"
        )
        return

    search_start = parse_datetime(
        search_start_text
    )

    if debut_cutoff < search_start:

        raise RuntimeError(
            "\n"
            "現在のDEBUT_WITHIN_YEARSでは、"
            "取得済みDBの期間が不足しています。\n"
            "\n"
            f"DB取得開始: {search_start}\n"
            f"必要な集計開始: {debut_cutoff}\n"
            "\n"
            "config.pyを変更したあと、"
            "fetch_niconico.pyを再実行してください。"
        )


def load_creator_videos(
    conn: sqlite3.Connection,
) -> dict[str, list[tuple[str, str, int]]]:
    """
    全動画を投稿者ごとに読み込む。
    """

    creators: dict[
        str,
        list[
            tuple[
                str,
                str,
                int,
            ]
        ],
    ] = defaultdict(list)

    cursor = conn.execute(
        """
        SELECT
            user_id,
            content_id,
            start_time,
            view_counter
        FROM videos
        ORDER BY user_id
        """
    )

    for (
        user_id,
        content_id,
        start_time,
        view_counter,
    ) in cursor:

        creators[str(user_id)].append(
            (
                str(content_id),
                str(start_time),
                int(view_counter),
            )
        )

    return creators


def calculate_statistic(
    values: list[int],
) -> float:
    """
    指定された統計量を計算する。
    """

    if STATISTIC == "mean":
        return float(
            statistics.mean(values)
        )

    if STATISTIC == "median":
        return float(
            statistics.median(values)
        )

    raise ValueError(
        f"Unknown STATISTIC: {STATISTIC}"
    )


def aggregate_creators(
    creators: dict[
        str,
        list[
            tuple[
                str,
                str,
                int,
            ]
        ],
    ],
    debut_cutoff: datetime,
) -> list[dict]:
    """
    投稿者ごとの上位N作品を集計する。
    """

    result: list[dict] = []

    for user_id, videos in creators.items():

        first_video = min(
            videos,
            key=lambda item: parse_datetime(
                item[1]
            ),
        )

        first_post_time = parse_datetime(
            first_video[1]
        )

        # 集計開始日より前に動画がある投稿者は除外
        if first_post_time < debut_cutoff:
            continue

        sorted_videos = sorted(
            videos,
            key=lambda item: (
                item[2],
                item[1],
            ),
            reverse=True,
        )

        top_videos = sorted_videos[:TOP_N]

        top_views = [
            video[2]
            for video in top_videos
        ]

        top_content_ids = [
            video[0]
            for video in top_videos
        ]

        # N作品未満の場合は0で補う
        missing_count = (
            TOP_N - len(top_views)
        )

        if missing_count > 0:

            top_views.extend(
                [0] * missing_count
            )

            top_content_ids.extend(
                [""] * missing_count
            )

        value = calculate_statistic(
            top_views
        )

        result.append(
            {
                "user_id": user_id,
                "first_post_time": (
                    first_post_time.isoformat()
                ),
                "song_count": len(videos),
                "top_views": top_views,
                "top_content_ids": (
                    top_content_ids
                ),
                "statistic": value,
            }
        )

    result.sort(
        key=lambda item: item["statistic"],
        reverse=True,
    )

    return result


def write_creator_csv(
    creators: list[dict],
) -> None:
    """
    投稿者ごとの集計結果をCSVへ保存する。
    """

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    statistic_column = (
        f"top_{TOP_N}_"
        f"{STATISTIC}_views"
    )

    fieldnames = [
        "user_id",
        "first_post_time",
        "song_count",
    ]

    for rank in range(1, TOP_N + 1):

        fieldnames.append(
            f"top_{rank}_content_id"
        )

        fieldnames.append(
            f"top_{rank}_views"
        )

    fieldnames.append(
        statistic_column
    )

    with CREATOR_CSV_PATH.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )

        writer.writeheader()

        for creator in creators:

            row = {
                "user_id": (
                    creator["user_id"]
                ),
                "first_post_time": (
                    creator[
                        "first_post_time"
                    ]
                ),
                "song_count": (
                    creator["song_count"]
                ),
            }

            for index in range(TOP_N):

                rank = index + 1

                row[
                    f"top_{rank}_content_id"
                ] = creator[
                    "top_content_ids"
                ][index]

                row[
                    f"top_{rank}_views"
                ] = creator[
                    "top_views"
                ][index]

            row[statistic_column] = (
                creator["statistic"]
            )

            writer.writerow(row)


def create_histogram(
    creators: list[dict],
) -> None:
    """
    上位N作品の統計量について、
    X軸を対数にしたヒストグラムを作成する。
    """

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    all_values = [
        creator["statistic"]
        for creator in creators
    ]

    zero_count = sum(
        value <= 0
        for value in all_values
    )

    # 対数軸には0以下を表示できないので除外
    positive_values = np.array(
        [
            value
            for value in all_values
            if value > 0
        ],
        dtype=float,
    )

    if len(positive_values) == 0:

        raise RuntimeError(
            "正の統計値が1件もないため、"
            "対数ヒストグラムを作成できません。"
        )

    max_value = float(
        positive_values.max()
    )

    # --------------------------------------------------------
    # 横軸の下限は必ず1 (= 10^0)
    # --------------------------------------------------------

    lower = 1.0

    if max_value <= 1:
        upper = 10.0
    else:
        upper = 10 ** math.ceil(
            math.log10(max_value)
        )

    bins = np.logspace(
        math.log10(lower),
        math.log10(upper),
        HISTOGRAM_BINS + 1,
    )

    fig, ax = plt.subplots(
        figsize=(12, 7)
    )

    ax.hist(
        positive_values,
        bins=bins,
    )

    ax.set_xscale("log")

    # 10^0より左を表示しない
    ax.set_xlim(
        left=1,
        right=upper,
    )

    # --------------------------------------------------------
    # 日本語ラベル
    # --------------------------------------------------------

    if STATISTIC == "mean":
        statistic_label = "平均再生数"
        statistic_name = "平均"

    else:
        statistic_label = "中央値"
        statistic_name = "中央値"

    ax.set_xlabel(
        f"再生数上位{TOP_N}作品の{statistic_label}",
        fontsize=AXIS_LABEL_FONT_SIZE,
        labelpad=12,
    )

    ax.set_ylabel(
        "ボカロP数",
        fontsize=AXIS_LABEL_FONT_SIZE,
        labelpad=12,
    )

    ax.set_title(
        (
            f"再生数上位{TOP_N}作品の{statistic_label}分布"
            f"（初投稿{DEBUT_WITHIN_YEARS}年以内のボカロP）"
        ),
        fontsize=TITLE_FONT_SIZE,
        pad=17,
    )

    # 目盛りの文字サイズ
    ax.tick_params(
        axis="both",
        which="major",
        labelsize=TICK_LABEL_FONT_SIZE,
    )

    ax.tick_params(
        axis="both",
        which="minor",
        labelsize=TICK_LABEL_FONT_SIZE - 2,
    )

    # X軸のみ薄いグリッド
    ax.grid(
        True,
        which="major",
        axis="x",
        alpha=0.20,
    )

    ax.grid(
        True,
        which="minor",
        axis="x",
        alpha=0.08,
    )

    # --------------------------------------------------------
    # 0再生のP数
    #
    # 主役ではないため、小さめ・薄めに表示
    # --------------------------------------------------------

    if zero_count > 0:

        ax.text(
            0.995,
            0.985,
            (
                f"※ {statistic_name}が0再生のボカロP："
                f"{zero_count:,}人"
            ),
            transform=ax.transAxes,
            horizontalalignment="right",
            verticalalignment="top",
            fontsize=ZERO_NOTE_FONT_SIZE,
            alpha=0.55,
        )

    fig.tight_layout()

    fig.savefig(
        HISTOGRAM_PATH,
        dpi=FIGURE_DPI,
        bbox_inches="tight",
    )

    plt.close(fig)

    print()
    print(
        f"ヒストグラム: "
        f"{HISTOGRAM_PATH}"
    )

    print(
        f"対象P数: "
        f"{len(all_values):,}"
    )

    print(
        f"{statistic_name}=0: "
        f"{zero_count:,}"
    )


def print_summary(
    creators: list[dict],
) -> None:
    """
    基本統計量をターミナルへ表示する。
    """

    values = [
        creator["statistic"]
        for creator in creators
    ]

    if not values:
        print(
            "対象となる投稿者がいません。"
        )
        return

    print()
    print("=" * 60)
    print("集計結果")
    print("=" * 60)

    print(
        f"対象ボカロP数: "
        f"{len(values):,}"
    )

    print(
        f"上位曲数: "
        f"{TOP_N}"
    )

    print(
        f"統計量: "
        f"{STATISTIC}"
    )

    print(
        f"全Pの統計値の平均: "
        f"{statistics.mean(values):,.2f}"
    )

    print(
        f"全Pの統計値の中央値: "
        f"{statistics.median(values):,.2f}"
    )

    sorted_values = sorted(values)

    for percentile in [
        25,
        50,
        75,
        90,
        95,
        99,
    ]:

        value = np.percentile(
            sorted_values,
            percentile,
        )

        print(
            f"{percentile:>2}パーセンタイル: "
            f"{value:,.2f}"
        )


def main() -> None:

    validate_config()

    # 日本語フォント設定
    setup_japanese_font()

    if not DATABASE_PATH.exists():

        raise FileNotFoundError(
            "\n"
            f"DBがありません:\n"
            f"{DATABASE_PATH}\n"
            "\n"
            "先に以下を実行してください。\n"
            "\n"
            "python fetch_niconico.py"
        )

    conn = sqlite3.connect(
        DATABASE_PATH
    )

    try:

        metadata = read_metadata(
            conn
        )

        debut_cutoff = (
            determine_debut_cutoff(
                metadata
            )
        )

        validate_database_range(
            metadata,
            debut_cutoff,
        )

        print("=" * 60)
        print(
            "ニコニコ ボカロP再生数分析"
        )
        print("=" * 60)

        print(
            f"対象:"
            f" 過去{DEBUT_WITHIN_YEARS}年以内"
            f"にデビューしたP"
        )

        print(
            f"上位曲数: {TOP_N}"
        )

        print(
            f"統計量: {STATISTIC}"
        )

        print(
            f"デビュー判定境界: "
            f"{debut_cutoff.date()}"
        )

        print()
        print(
            "DBから動画データを読み込んでいます..."
        )

        creator_videos = (
            load_creator_videos(
                conn
            )
        )

        print(
            f"DB内投稿者数: "
            f"{len(creator_videos):,}"
        )

        creators = aggregate_creators(
            creator_videos,
            debut_cutoff,
        )

        write_creator_csv(
            creators
        )

        create_histogram(
            creators
        )

        print_summary(
            creators
        )

        print()
        print(
            f"CSV: "
            f"{CREATOR_CSV_PATH}"
        )

    finally:
        conn.close()


if __name__ == "__main__":
    main()