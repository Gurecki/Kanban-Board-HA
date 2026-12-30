from base64 import b64decode, b64encode
import logging
from pathlib import Path
from re import fullmatch
from uuid import uuid4

from .model import require, tasks_by_id


def file_ids(boards):
    return {file["id"] for _, _, task in tasks_by_id(boards).values()
            for file in task.get("files", [])}


class Attachments:
    def __init__(self, hass):
        self.hass = hass

    @property
    def folder(self):
        return Path(self.hass.config.path(".storage", "kanban_home_files"))

    def write(self, key, encoded):
        require(isinstance(encoded, str) and len(encoded) <= 6990508)
        content = b64decode(encoded, validate=True)
        require(0 < len(content) <= 5 * 1024 * 1024)
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.folder / key).open("xb") as output:
            output.write(content)

    async def add(self, task, upload):
        key = uuid4().hex
        task.setdefault("files", []).append({"id": key, "name": upload.get("name")})
        try:
            await self.hass.async_add_executor_job(self.write, key, upload.get("data"))
        except OSError:
            await self.remove({key})
            raise
        return key

    def read(self, key):
        return b64encode((self.folder / key).read_bytes()).decode("ascii")

    def clean(self, keys, keep):
        folder = self.folder
        if keys is None:
            keys = {path.name for path in folder.glob("*") if fullmatch("[0-9a-f]{32}", path.name)} - keep
        for key in keys:
            try:
                (folder / key).unlink(missing_ok=True)
            except OSError:
                logging.getLogger(__name__).exception("Could not remove attachment %s", key)

    async def remove(self, keys):
        if keys:
            await self.hass.async_add_executor_job(self.clean, keys, set())
