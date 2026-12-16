import dataclasses
from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Any

from aiosqlite import Row, connect

from bspu_profcom_bot_hayeu.db.connect import database as db


class DbModel(ABC):
    @abstractmethod
    def to_row(template) -> dict[str, Any]: ...

    @staticmethod
    @abstractmethod
    def _from_row(row: Row) -> Any: ...

    @staticmethod
    @abstractmethod
    def from_row(row: Row | None) -> Any | None: ...

    @staticmethod
    @abstractmethod
    def from_rows(rows: Iterable[Row]) -> Iterable[Any]: ...

    @staticmethod
    @abstractmethod
    async def new(*args, **kwargs): ...

    @staticmethod
    @abstractmethod
    async def pull(id) -> Any | None: ...

    @abstractmethod
    async def update(**kwargs) -> Any: ...

    @staticmethod
    async def default_update(obj: object, table: str, **kwargs):
        assert dataclasses.is_dataclass(obj)
        assert hasattr(obj, "id")
        assert hasattr(obj, "in_db")
        for key in kwargs:
            assert hasattr(obj, key)

        new_obj = dataclasses.replace(obj, **kwargs)  # type: ignore

        if obj.in_db:
            async with connect(db) as conn:
                await conn.execute(
                    f"UPDATE {table} SET"
                    + " ,".join([f"{key}=:{key}" for key in kwargs])
                    + "WHERE id=:id",
                    kwargs | {"id": str(obj.id)},
                )
                await conn.commit()

        return new_obj

    @abstractmethod
    async def delete(self): ...
