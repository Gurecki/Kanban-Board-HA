import asyncio
import logging
from urllib.parse import urlencode

from .model import completed, tasks_by_id

LOGGER = logging.getLogger(__name__)


class Notifications:
    def __init__(self, hass, store):
        self.hass = hass
        self.store = store
        self.options = {}
        self.sent = {}
        self.lock = asyncio.Lock()

    def targets(self, people):
        phones = {self.options.get(person, "") for person in people}
        return {phone for phone in phones if phone.startswith("mobile_app_")}

    async def send(self, phone, board, task, title):
        if not self.hass.services.has_service("notify", phone):
            return False
        url = "/kanban-home?" + urlencode({"board": board["id"]})
        try:
            await self.hass.services.async_call("notify", phone, {
                "title": title,
                "message": f'{board["name"]}: {task["name"]}',
                "data": {"url": url, "clickAction": url},
            }, blocking=True)
        except Exception:
            LOGGER.exception("Unable to send Kanban notification to %s", phone)
            return False
        return True

    def changed(self, previous, boards):
        before = tasks_by_id(previous)
        after = tasks_by_id(boards)
        for key in before.keys() | after.keys():
            old = before.get(key)
            new = after.get(key)
            board, column, task = new or old
            if not new:
                action = "deleted"
            elif not old:
                action = "created"
            elif completed(column) and not completed(old[1]):
                action = "completed"
            elif old[1]["id"] != column["id"]:
                action = "moved"
            elif old[2] != task or completed(old[1]) != completed(column):
                action = "updated"
            else:
                continue
            self.hass.bus.async_fire("kanban_home_task", {
                "action": action, "board": board["name"], "board_id": board["id"],
                "column": column["name"], "column_id": column["id"],
                "task_id": key, "title": task["name"], "people": list(task["people"]),
                "due": task["due"], "completed": completed(column),
            })
            if new and not completed(column) and self.options.get("notify_assignment"):
                previous_people = old[2]["people"] if old else []
                for phone in self.targets(task["people"]) - self.targets(previous_people):
                    self.hass.async_create_task(self.send(phone, board, task, "New assignment"))

    async def check(self, now, view):
        async with self.lock:
            if view.state is None:
                return
            today = now.date().isoformat()
            sent = {key: value for key, value in self.sent.items() if value.startswith(today)}
            for board, column, task in tasks_by_id(view.state["boards"]).values():
                reminder = task.get("reminder")
                if (completed(column) or task["due"] != today or not reminder
                        or reminder > now.strftime("%H:%M")):
                    continue
                for phone in self.targets(task["people"]):
                    key = f'{task["id"]}:{phone}'
                    stamp = f"{today}T{reminder}"
                    if sent.get(key) != stamp and await self.send(phone, board, task, "Task due today"):
                        sent[key] = stamp
            if sent != self.sent:
                await self.store.async_save(sent)
                self.sent = sent