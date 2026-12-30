import asyncio
import logging
from time import time
from urllib.parse import urlencode
from uuid import uuid4

from .model import completed, tasks_by_id

LOGGER = logging.getLogger(__name__)


class Notifications:
    def __init__(self, hass, store):
        self.hass = hass
        self.store = store
        self.options = {}
        self.sent = {}
        self.lock = asyncio.Lock()
        self.actions = {}
        self.snoozed = {}

    def reset(self):
        self.actions.clear()
        self.snoozed.clear()

    def active(self, rows, key, phone):
        row = rows.get(key)
        return row and not completed(row[1]) and phone in self.targets(row[2]["people"])

    async def handle_action(self, event, view):
        action = event.data.get("action")
        if not isinstance(action, str) or not action.startswith("KANBAN_"):
            return
        command, _, token = action.partition(":")
        if command not in ("KANBAN_DONE", "KANBAN_SNOOZE"):
            return
        async with view.lock:
            pending = self.actions.get(token)
            if not pending or view.state is None:
                return
            key, phone, expires = pending
            rows = tasks_by_id(view.state["boards"])
            if expires <= time() or not self.active(rows, key, phone):
                self.actions.pop(token, None)
                return
            if command == "KANBAN_SNOOZE":
                self.snoozed[key, phone] = time() + 900
            else:
                await view.complete(key, event)
            self.actions.pop(token, None)

    def targets(self, people):
        phones = {self.options.get(person, "") for person in people}
        return {phone for phone in phones if phone.startswith("mobile_app_")}

    async def send(self, phone, board, task, title):
        url = "/kanban-home?" + urlencode({"board": board["id"]})
        token = uuid4().hex
        actions = []
        if not board.get("locked") and any(completed(column) for column in board["columns"]):
            actions.append({"action": f"KANBAN_DONE:{token}", "title": "Done"})
        actions.extend([
            {"action": f"KANBAN_SNOOZE:{token}", "title": "Snooze 15 min"},
            {"action": "URI", "title": "Open", "uri": url},
        ])
        if not await self.deliver(phone, title, f'{board["name"]}: {task["name"]}', url, actions):
            return False
        self.actions[token] = (task["id"], phone, time() + 86400)
        return True

    async def deliver(self, phone, title, message, url, actions):
        if not self.hass.services.has_service("notify", phone):
            return False
        try:
            await self.hass.services.async_call("notify", phone, {
                "title": title,
                "message": message,
                "data": {"url": url, "clickAction": url, "actions": actions},
            }, blocking=True)
        except Exception:
            LOGGER.exception("Unable to send SmartBoard Home notification to %s", phone)
            return False
        return True

    async def daily_summaries(self, rows, today, clock, sent):
        for person, phone in self.options.items():
            if not person.startswith('person.') or not phone.startswith('mobile_app_'):
                continue
            schedule = self.options.get(f'summary_{person}', 'off')
            key = f'summary:{person}'
            if schedule == 'off' or schedule > clock or key in sent:
                continue
            assigned = [(board, task) for board, column, task in rows.values()
                        if not completed(column) and person in task['people']]
            if not assigned:
                sent[key] = today
                continue
            assigned.sort(key=lambda row: (row[1]['due'] or 'z', ('High', 'Medium', 'Low').index(row[1]['priority'])))
            overdue = sum(0 < len(task['due']) and task['due'] < today for _, task in assigned)
            due = sum(task['due'] == today for _, task in assigned)
            lines = [f'{len(assigned)} open, {overdue} overdue, {due} due today']
            for board, task in assigned[:5]:
                date = task['due'] or 'No date'
                lines.append(f"{date} | {board['name'][:30]}: {task['name'][:80]}")
            if len(assigned) > 5:
                lines.append(f'+{len(assigned) - 5} more')
            state = self.hass.states.get(person)
            name = state.name if state else person
            url = '/kanban-home?' + urlencode({'board': assigned[0][0]['id'], 'person': person})
            if await self.deliver(phone, f'Daily summary: {name}', '\n'.join(lines), url, []):
                sent[key] = today

    def changed(self, previous, boards):
        before = tasks_by_id(previous)
        after = tasks_by_id(boards)
        for token, (key, phone, _) in list(self.actions.items()):
            if not self.active(after, key, phone):
                del self.actions[token]
        for key, phone in list(self.snoozed):
            if not self.active(after, key, phone):
                del self.snoozed[key, phone]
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
            timestamp = time()
            self.actions = {token: record for token, record in self.actions.items() if record[2] > timestamp}
            rows = tasks_by_id(view.state["boards"])
            for (key, phone), deadline in list(self.snoozed.items()):
                if deadline <= timestamp and self.active(rows, key, phone):
                    board, _, task = rows[key]
                    if await self.send(phone, board, task, "Snoozed task"):
                        self.snoozed.pop((key, phone), None)
            sent = {key: value for key, value in self.sent.items() if value.startswith(today)}
            await self.daily_summaries(rows, today, now.strftime('%H:%M'), sent)
            for board, column, task in rows.values():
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