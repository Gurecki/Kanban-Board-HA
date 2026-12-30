import asyncio
import logging
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration

from .attachments import Attachments, file_ids
from .model import activity, apply_recurrence, completed, initial_state, require, tasks_by_id, validate
from .notifications import Notifications
from .voice import register_voice

DOMAIN = "kanban_home"
CONF_SIDEBAR_TITLE = "sidebar_title"
DEFAULT_SIDEBAR_TITLE = "SmartBoard Home"
LEGACY_TITLE = "Kanban Home"
PANEL = "kanban-home"
SCRIPT = "/kanban_home/panel.js"


class BoardView(HomeAssistantView):
    url = "/api/kanban_home/boards"
    name = "api:kanban_home:boards"
    requires_auth = True

    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, DOMAIN)
        self.files = Attachments(hass)
        self.notifications = Notifications(hass, Store(hass, 1, DOMAIN + "_reminders"))
        self.state = None
        self.lock = asyncio.Lock()

    async def get(self, request):
        if self.state is None:
            return self.json_message("Integration disabled", 503)
        if request is not None and "file" in request.query:
            key = request.query["file"]
            if key not in file_ids(self.state["boards"]):
                return self.json_message("Unknown attachment", 404)
            try:
                content = await self.hass.async_add_executor_job(self.files.read, key)
            except FileNotFoundError:
                return self.json_message("Attachment missing", 404)
            return self.json({"data": content})
        return self.json(self.state)

    async def apply_edits(self, data, actor):
        boards = data["boards"]
        previous = self.state["boards"]
        before = tasks_by_id(previous)
        after = tasks_by_id(boards)
        for key, (_, _, task) in after.items():
            old = before[key][2] if key in before else {}
            require(task.get("comments", []) == old.get("comments", []))
            files = task.get("files", [])
            require(all(file in old.get("files", []) for file in files))
            require(len({file["id"] for file in files}) == len(files))
        if "comment" in data or "upload" in data:
            key = data.get("taskId")
            require(isinstance(key, str) and key in after)
            board, _, task = after[key]
            require(not board.get("locked"))
            if "comment" in data:
                task.setdefault("comments", []).append({
                    "author": actor, "at": datetime.now(timezone.utc).isoformat(), "text": data["comment"]
                })
        added = None
        try:
            if "upload" in data:
                require(isinstance(data["upload"], dict))
                added = await self.files.add(task, data["upload"])
            for old in previous:
                if old.get("locked"):
                    current = next((b for b in boards if b["id"] == old["id"]), None)
                    require(current is not None and {**current, "locked": True} == old)
            await self.commit(boards, actor)
        finally:
            if added and added not in file_ids(self.state["boards"]):
                await self.files.remove({added})

    async def post(self, request):
        try:
            data = await request.json()
            if not isinstance(data, dict) or type(data.get("revision")) is not int:
                raise ValueError
            boards = data.get("boards")
            validate(boards)
        except ValueError:
            return self.json_message("Invalid board data", 400)
        async with self.lock:
            if self.state is None:
                return self.json_message("Integration disabled", 503)
            if data["revision"] != self.state["revision"]:
                return self.json_message("Board changed", 409)
            try:
                await self.apply_edits(data, request['hass_user'].name or 'Home Assistant user')
            except (ValueError, OverflowError):
                return self.json_message("Invalid edit or locked board", 400)
            except Exception:
                logging.getLogger(__name__).exception("Failed to persist boards")
                return self.json_message("Save failed", 500)
            return self.json(self.state)

    async def actor(self, source, fallback):
        user_id = source.context.user_id
        if isinstance(user_id, str) and user_id:
            user = await self.hass.auth.async_get_user(user_id)
            if user and user.name:
                return user.name
        return fallback

    async def commit(self, boards, actor):
        previous = self.state["boards"]
        apply_recurrence(previous, boards)
        validate(boards)
        updated = {"revision": self.state["revision"] + 1, "boards": boards,
               "activity": activity(self.state, boards, actor)}
        await self.store.async_save(updated)
        self.state = updated
        await self.files.remove(file_ids(previous) - file_ids(boards))
        self.hass.bus.async_fire("kanban_home_changed", {"revision": updated["revision"]})
        self.notifications.changed(previous, boards)

    async def complete(self, key, event, fallback="Companion app"):
        boards = deepcopy(self.state["boards"])
        board, column, task = tasks_by_id(boards)[key]
        target = next((candidate for candidate in board["columns"] if completed(candidate)), None)
        if board.get("locked") or target is None or completed(column):
            return
        column["tasks"].remove(task)
        target["tasks"].append(task)
        await self.commit(boards, await self.actor(event, fallback))

    async def action(self, call):
        def find(items, value):
            matches = [item for item in items if value in (item["id"], item["name"])]
            if len(matches) != 1:
                raise ServiceValidationError("Specify a unique board or column name or ID")
            return matches[0]

        async with self.lock:
            if self.state is None:
                raise ServiceValidationError("SmartBoard Home is disabled")
            data = call.data
            boards = deepcopy(self.state["boards"])
            board = find(boards, data.get("board"))
            if board.get("locked"):
                raise ServiceValidationError("Board is locked")
            target = find(board["columns"], data.get("column"))
            if call.service == "create_task":
                task = {"id": uuid4().hex, "name": data.get("title"),
                        "priority": data.get("priority", "Medium"), "people": data.get("people", []),
                        **{field: data.get(field, "") for field in ("description", "due", "reminder", "repeat")}}
            else:
                for source in board["columns"]:
                    task = next((item for item in source["tasks"] if item["id"] == data.get("task_id")), None)
                    if task:
                        if task.get("archived"):
                            raise ServiceValidationError("Restore the archived task first")
                        source["tasks"].remove(task)
                        break
                else:
                    raise ServiceValidationError("Unknown task ID")
            target["tasks"].append(task)
            try:
                validate(boards)
                await self.commit(boards, await self.actor(call, 'Automation'))
            except (ValueError, OverflowError) as error:
                raise ServiceValidationError("Invalid SmartBoard Home task or schedule") from error


async def async_setup(hass, config):
    view = BoardView(hass)
    hass.data[DOMAIN] = view
    for service in ("create_task", "move_task"):
        hass.services.async_register(DOMAIN, service, view.action)
    hass.http.register_view(view)
    await hass.http.async_register_static_paths([
        StaticPathConfig(SCRIPT, str(Path(__file__).with_name("panel.js")), False)
    ])
    return True


async def async_setup_entry(hass, entry):
    integration = await async_get_integration(hass, DOMAIN)
    query = urlencode({"v": integration.manifest["version"]})
    if entry.title == LEGACY_TITLE or entry.options.get(CONF_SIDEBAR_TITLE) == LEGACY_TITLE:
        options = dict(entry.options)
        if options.get(CONF_SIDEBAR_TITLE) == LEGACY_TITLE:
            del options[CONF_SIDEBAR_TITLE]
        hass.config_entries.async_update_entry(
            entry, title=DEFAULT_SIDEBAR_TITLE if entry.title == LEGACY_TITLE else entry.title, options=options
        )
    view = hass.data[DOMAIN]
    async with view.lock:
        state = await view.store.async_load()
        if state is None:
            state = initial_state()
            await view.store.async_save(state)
        validate(state["boards"])
        await hass.async_add_executor_job(view.files.clean, None, file_ids(state["boards"]))
        view.state = state
    async with view.notifications.lock:
        view.notifications.options = entry.options
        view.notifications.sent = await view.notifications.store.async_load() or {}

    async def check_reminders(now):
        await view.notifications.check(now, view)

    async def handle_action(event):
        await view.notifications.handle_action(event, view)

    entry.async_on_unload(hass.bus.async_listen("mobile_app_notification_action", handle_action))
    entry.async_on_unload(async_track_time_change(hass, check_reminders, second=0))
    register_voice(hass, entry, view)
    await panel_custom.async_register_panel(
        hass, frontend_url_path=PANEL, webcomponent_name=PANEL,
        sidebar_title=entry.options.get(CONF_SIDEBAR_TITLE, DEFAULT_SIDEBAR_TITLE),
        sidebar_icon="mdi:view-column-outline",
        module_url=f"{SCRIPT}?{query}",
    )
    return True


async def async_unload_entry(hass, entry):
    view = hass.data[DOMAIN]
    async with view.lock:
        view.state = None
    async with view.notifications.lock:
        view.notifications.reset()
    frontend.async_remove_panel(hass, PANEL)
    return True