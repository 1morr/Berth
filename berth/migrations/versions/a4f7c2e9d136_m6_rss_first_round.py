"""Feed 選過的第一輪跟著它存下來（票 324）。

`rss_feeds.first_round` 是 `all`（全部）或 `later`（只追之後的）；`NULL` 是還沒選，一筆都不送。
0.5.2 以前只記了選的時刻（`primed_at`），選的是哪一個要從 Item 推定：

- `primed_at` 是 `NULL`：還沒選，不動。
- Mikan：一律 `all`。加的那一刻程式自己寫 `primed_at`，從來沒讓人選。
- 選的那一刻之前就看過、現在還在等的（`unbound`、`matched`）：當時選「只追之後的」會把它們全部略過，
  所以是 `all`。
- 其餘：`later`。之後才冒出來的舊集不送，新集照送。已經送出的（`downloaded`）不算選過「全部」的
  證據：選「只追之後的」、再逐筆放行過的也長這樣。

`rss_feeds.first_listed_at` 是第一次讀到站上清單的那一刻（空清單也算）；`NULL` 是還沒讀到過。
nyaa、acg.rip 選過第一輪的一定讀過（0.5.2 先讀才選）；其餘的輪詢過、而且沒有失敗或已經有 Item 的
算讀過。

只寫這兩欄，Item 的狀態不動。

Revision ID: a4f7c2e9d136
Revises: b8d4f2a6c193
Create Date: 2026-12-26 20:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a4f7c2e9d136"
down_revision: str | None = "b8d4f2a6c193"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SEEN = (
    "EXISTS (SELECT 1 FROM rss_items WHERE rss_items.feed_id = rss_feeds.id"
    " AND rss_items.seen_at <= rss_feeds.primed_at AND rss_items.status IN ({}))"
)


def upgrade() -> None:
    # 原生 `ADD COLUMN`、不重建表：`rss_items.feed_id` 是 `ON DELETE CASCADE`，重建會刪掉 Item。
    op.add_column("rss_feeds", sa.Column("first_round", sa.Text(), nullable=True))
    op.execute(
        "UPDATE rss_feeds SET first_round = CASE"
        " WHEN kind = 'mikan' THEN 'all'"
        f" WHEN {_SEEN.format("'unbound', 'matched'")} THEN 'all'"
        " ELSE 'later' END"
        " WHERE primed_at IS NOT NULL"
    )
    op.add_column("rss_feeds", sa.Column("first_listed_at", sa.Text(), nullable=True))
    op.execute(
        "UPDATE rss_feeds SET first_listed_at = CASE"
        " WHEN kind != 'mikan' AND primed_at IS NOT NULL THEN primed_at"
        " WHEN last_polled_at IS NOT NULL AND (poll_error = ''"
        " OR EXISTS (SELECT 1 FROM rss_items WHERE rss_items.feed_id = rss_feeds.id))"
        " THEN last_polled_at END"
    )


def downgrade() -> None:
    op.drop_column("rss_feeds", "first_listed_at")
    op.drop_column("rss_feeds", "first_round")
