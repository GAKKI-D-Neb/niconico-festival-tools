from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from src.models.video import Video


class ExcelStorage:
    """
    Excelファイルの入出力
    """

    def __init__(self, config: dict) -> None:
        self.config = config

    # ---------------------------------------------------------
    # Input
    # ---------------------------------------------------------

    def load_users(self) -> dict[int, str]:
        """
        ユーザー一覧を取得する

        Returns:
            {
                user_id: user_name,
                ...
            }
        """

        path = self.config["input"]["user_excel"]
        sheet_name = self.config["input"]["sheet_name"]

        user_id_column = self.config["input"]["user_id_column"]
        user_name_column = self.config["input"]["user_name_column"]

        workbook = openpyxl.load_workbook(
            path,
            data_only=True,
        )

        sheet = workbook[sheet_name]

        headers = {
            cell.value: cell.column
            for cell in sheet[1]
        }

        if user_id_column not in headers:
            raise ValueError(
                f"{user_id_column} 列が存在しません。"
            )

        if user_name_column not in headers:
            raise ValueError(
                f"{user_name_column} 列が存在しません。"
            )

        id_col = headers[user_id_column]
        name_col = headers[user_name_column]

        users: dict[int, str] = {}

        for row in range(2, sheet.max_row + 1):

            user_id = sheet.cell(
                row=row,
                column=id_col,
            ).value

            user_name = sheet.cell(
                row=row,
                column=name_col,
            ).value

            if user_id is None:
                continue

            try:
                user_id = int(user_id)
            except (TypeError, ValueError):
                continue

            users[user_id] = "" if user_name is None else str(user_name)

        workbook.close()

        return users

    # ---------------------------------------------------------
    # Output
    # ---------------------------------------------------------

    def save_videos(
        self,
        videos: list[Video],
    ) -> None:
        """
        動画一覧をExcelへ保存
        """

        output_path = Path(
            self.config["output"]["result_excel"]
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        workbook = openpyxl.Workbook()

        sheet = workbook.active
        sheet.title = "Result"

        columns = self.config["columns"]

        # -------------------------
        # Header
        # -------------------------

        for col, name in enumerate(columns, start=1):

            cell = sheet.cell(
                row=1,
                column=col,
            )

            cell.value = name
            cell.font = Font(bold=True)

        # -------------------------
        # Data
        # -------------------------

        for row_index, video in enumerate(videos, start=2):

            row = video.to_excel_row()

            for col_index, key in enumerate(columns, start=1):

                cell = sheet.cell(
                    row=row_index,
                    column=col_index,
                )

                value = row.get(key, "")

                cell.value = value

                if (
                    key == "url"
                    and self.config["options"]["hyperlink"]
                    and value
                ):
                    cell.hyperlink = value
                    cell.style = "Hyperlink"

        # -------------------------
        # Auto Filter
        # -------------------------

        sheet.auto_filter.ref = sheet.dimensions

        # -------------------------
        # Auto Width
        # -------------------------

        for column_cells in sheet.columns:

            max_length = 0

            column_letter = get_column_letter(
                column_cells[0].column
            )

            for cell in column_cells:

                if cell.value is None:
                    continue

                max_length = max(
                    max_length,
                    len(str(cell.value)),
                )

            sheet.column_dimensions[
                column_letter
            ].width = min(
                max_length + 2,
                60,
            )

        workbook.save(output_path)
        workbook.close()