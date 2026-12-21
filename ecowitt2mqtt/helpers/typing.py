"""Define typing helpers."""

from collections.abc import Collection
from datetime import datetime

CalculatedValueType = Collection[str] | float | str | datetime | None
PreCalculatedValueType = float | str
