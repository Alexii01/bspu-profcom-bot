import dataclasses
import string
from collections.abc import Iterable
from typing import Any
from uuid import UUID, uuid4

import aiosqlite
import bcrypt

from bspu_profcom_bot_hayeu import constants
from bspu_profcom_bot_hayeu.db.connect import database as db
from bspu_profcom_bot_hayeu.db.db_model_base import DbModel
from bspu_profcom_bot_hayeu.services import password


@dataclasses.dataclass(frozen=True)
class Admin(DbModel):
    id: UUID
    public_name: str
    user_id: int | None
    flags: constants.AdminFlags
    in_db: bool

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    # select admin by id
    # select admin by user_id
    # select where user_id is null (and passwd)
    # select admin by flags
    #   select maintainers ids (by extension)
    #   select maintainers ids with flags (by extension)
    # select admins without flags
    #   select non-super non-maintainer admins (by extension)
    # select admin names

    # insert admin (automatic)
    # update admin user_id
    # update admin name
    # delete admin by id
    # update flags

    # ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    @staticmethod
    def _from_row_with_passwd_hash(row: aiosqlite.Row) -> tuple[Admin, bytes]:
        return (
            Admin(
                id=UUID(row["id"]),
                public_name=row["public_name"],
                user_id=row["user_id"],
                flags=constants.AdminFlags(row["flags"]),
                in_db=True,
            ),
            row["password_hash"],
        )

    @staticmethod
    def _from_row(row: aiosqlite.Row) -> Admin:
        return Admin(
            id=UUID(row["id"]),
            public_name=row["public_name"],
            user_id=row["user_id"],
            flags=constants.AdminFlags(row["flags"]),
            in_db=True,
        )

    @staticmethod
    def from_row(row: aiosqlite.Row | None) -> Admin | None:
        return Admin._from_row(row) if row else None

    @staticmethod
    def from_rows(rows: Iterable[aiosqlite.Row]) -> Iterable[Admin]:
        return [Admin._from_row(row) for row in rows]

    def to_row(admin: Admin) -> dict[str, Any]:
        return {
            "id": str(admin.id),
            "public_name": admin.public_name,
            "user_id": admin.user_id if admin.user_id else None,
            "flags": admin.flags,
        }

    @staticmethod
    def _resolve_flags_pull(
        fields: str,
        with_flags: constants.AdminFlags | None = None,
        without_flags: constants.AdminFlags | None = None,
    ) -> tuple[str, dict]:
        if with_flags and without_flags:
            return (
                (
                    f"SELECT {fields} FROM {constants.AdminTable}"
                    " WHERE (flags & :with_flags) = :with_flags"
                    " AND (~flags & :without_flags) = :without_flags"
                ),
                {
                    "with_flags": int(with_flags),
                    "without_flags": int(without_flags),
                },
            )
        elif with_flags:
            return (
                (
                    f"SELECT {fields} FROM {constants.AdminTable}"
                    " WHERE (flags & :with_flags) = :with_flags"
                ),
                {"with_flags": int(with_flags)},
            )
        elif without_flags:
            return (
                (
                    f"SELECT {fields} FROM {constants.AdminTable}"
                    " WHERE (~flags & :without_flags) = :without_flags"
                ),
                {"without_flags": int(without_flags)},
            )
        else:
            return (f"SELECT {fields} FROM {constants.AdminTable}", {})

    @staticmethod
    async def new(
        *,
        public_name: str | None = None,
        name_base: str = "",
        flags: constants.AdminFlags | None = None,
    ) -> tuple[Admin, str]:
        """Generates a password and initialises the fields with default values,
        then INSERTs into db. Returns admin and password.

        Example: `[admin, passwd] = Admin.new(name_base="Admin ")`
        """
        passw = password.new(3, 6)
        flags = flags or constants.AdminFlags(0)

        instance = Admin(
            id=uuid4(),
            public_name=public_name
            if public_name
            else name_base.format(password.subsequence(string.digits, 6)),
            user_id=None,
            flags=flags,
            in_db=False,
        )

        admin = Admin.to_row(instance)
        admin["password_hash"] = bcrypt.hashpw(passw.encode("ascii"), bcrypt.gensalt())

        async with aiosqlite.connect(db) as conn:
            await conn.execute(
                f"INSERT INTO {constants.AdminTable} VALUES"
                " (:id, :public_name, :user_id, :password_hash, :flags)",
                admin,
            )
            await conn.commit()

        new_self = dataclasses.replace(instance, in_db=True)

        return (new_self, passw)

    @staticmethod
    async def pull(id: UUID) -> Admin | None:
        """Returns an admin associated with a user"""
        async with aiosqlite.connect(db) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                f"SELECT * FROM {constants.AdminTable} WHERE id=:id", {"id": str(id)}
            )
            return Admin.from_row(await cursor.fetchone())

    @staticmethod
    async def pull_by_user_id(user_id: int) -> Admin | None:
        """Returns an admin associated with a user"""
        async with aiosqlite.connect(db) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                f"SELECT * FROM {constants.AdminTable} WHERE user_id=:user_id",
                {"user_id": user_id},
            )
            return Admin.from_row(await cursor.fetchone())

    @staticmethod
    async def pull_by_flags(
        with_flags: constants.AdminFlags | None = None,
        without_flags: constants.AdminFlags | None = None,
    ) -> Iterable[Admin] | None:
        async with aiosqlite.connect(db) as conn:
            [cmd, args] = Admin._resolve_flags_pull("*", with_flags, without_flags)
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(cmd, args)
            return Admin.from_rows(await cursor.fetchall())

    @staticmethod
    async def unauthorised_with_passwd(password: str) -> Admin | None:
        async with aiosqlite.connect(db) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                f"SELECT * FROM {constants.AdminTable} WHERE user_id IS NULL"
            )
            async for row in cursor:
                if bcrypt.checkpw(password.encode("ascii"), row["password_hash"]):
                    return Admin.from_row(row)
        return None

    @staticmethod
    async def names(
        with_flags: constants.AdminFlags | None = None,
        without_flags: constants.AdminFlags | None = None,
    ) -> Iterable[str] | None:
        async with aiosqlite.connect(db) as conn:
            conn.row_factory = aiosqlite.Row
            [cmd, args] = Admin._resolve_flags_pull("public_name", with_flags, without_flags)
            cursor = await conn.execute(cmd, args)

            return [row[0] for row in (await cursor.fetchall())]

    async def update_user_id(self, user_id: int) -> Admin:
        if self.user_id or not self.in_db:
            return self

        async with aiosqlite.connect(db) as conn:
            print("Updating user id in db")
            await conn.execute(
                f"UPDATE {constants.AdminTable} SET user_id=:user_id WHERE id=:id",
                {
                    "user_id": user_id,
                    "id": str(self.id),
                },
            )
            await conn.commit()
        print("Updated user id in db")
        new_self = dataclasses.replace(self, user_id=user_id)
        return new_self

    async def update_name(self, name: str) -> Admin:
        """Update admin's name in db"""
        if self.in_db:
            async with aiosqlite.connect(db) as conn:
                await conn.execute(
                    f"UPDATE {constants.AdminTable} SET public_name=:public_name where id=:id",
                    {
                        "public_name": name,
                        "id": str(self.id),
                    },
                )
                await conn.commit()
        new_self = dataclasses.replace(self, public_name=name)
        return new_self

    async def delete(self) -> Admin:
        """Delete admin from db"""
        if self.in_db:
            async with aiosqlite.connect(db) as conn:
                await conn.execute(
                    f"DELETE FROM {constants.AdminTable} WHERE id=:id",
                    {"id": str(self.id)},
                )
                await conn.commit()
        new_self = dataclasses.replace(self, in_db=False)
        return new_self

    async def update(self: Admin, **kwargs) -> Admin:
        return await super().default_update(self, constants.AdminTable, **kwargs)

    async def _update_flags(self):
        if self.in_db:
            async with aiosqlite.connect(db) as conn:
                await conn.execute(
                    f""" UPDATE {constants.AdminTable}"""
                    """ SET flags = :flags"""
                    """ WHERE id=:id""",
                    {"id": str(self.id), "flags": int(self.flags)},
                )
                await conn.commit()

    async def add_flags(self, flags: constants.AdminFlags) -> Admin:
        new_self = dataclasses.replace(self, flags=(self.flags | flags))
        await new_self._update_flags()
        return new_self

    async def remove_flags(self, flags: constants.AdminFlags) -> Admin:
        new_self = dataclasses.replace(self, flags=(self.flags & ~flags))
        await new_self._update_flags()
        return new_self
