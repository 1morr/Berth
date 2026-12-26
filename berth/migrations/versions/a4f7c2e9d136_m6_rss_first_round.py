"""Feed 選過的第一輪跟著它存下來（票 324）。

`rss_feeds.first_round` 是 `all`（全部）或 `later`（只追之後的）；`NULL` 是還沒選，一筆都不送。
0.5.2 以前只記了選的時刻（`primed_at`），選的是哪一個要從 Item 推定：

- `primed_at` 是 `NULL`：還沒選，不動。
- Mikan：一律 `all`。加的那一刻程式自己寫 `primed_at`，從來沒讓人選。
- 選的那一刻之前就看過、現在還在等的（`unbound`、`matched`）：當時選「只追之後的」會把它們全部略過，
  所以是 `all`。
- 否則當時看過的有被略過的（`passed`）：`later`。
- 否則當時看過的已經送出（`downloaded`）：`all`。
- 都看不出來：`later`。之後才冒出來的舊集不送，新集照送。

只寫這一欄，Item 的狀態不動。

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
        f" WHEN {_SEEN.format("'passed'")} THEN 'later'"
        f" WHEN {_SEEN.format("'downloaded'")} THEN 'all'"
        " ELSE 'later' END"
        " WHERE primed_at IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("rss_feeds", "first_round")
