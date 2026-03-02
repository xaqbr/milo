import os

import peewee

# Initialize database connection.
db = peewee.SqliteDatabase(os.getenv("SQLITE_DB_PATH", ":memory:"))


def start_db():
    db.connect()
    db.create_tables([Character, ChannelWebhook])


class BaseModel(peewee.Model):
    class Meta:
        database = db


class Character(BaseModel):
    user_id = peewee.IntegerField()
    label = peewee.CharField(max_length=32)
    names = peewee.CharField(max_length=2048)
    personality = peewee.CharField(max_length=2048)
    avatar_urls = peewee.TextField(default="")

    def all_names(self) -> list[str]:
        return [name.strip() for name in self.names.split(",") if name.strip()]  # type: ignore

    def all_avatars(self) -> list[str]:
        return [url.strip() for url in self.avatar_urls.split(",") if url.strip()]  # type: ignore

    def has_multiple_names(self) -> bool:
        return self.names.count(",") > 0  # type: ignore

    class Meta:  # type: ignore
        indexes = ((("user_id", "label"), True),)


class ChannelWebhook(BaseModel):
    channel_id = peewee.IntegerField(unique=True)
    webhook_id = peewee.IntegerField()
