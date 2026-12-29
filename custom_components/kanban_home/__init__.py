import asyncio
import logging
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store

from .model import activity, apply_recurrence, completed, initial_state, tasks_by_id, validate
from .notifications import Notifications

DOMAIN = "kanban_home"
CONF_SIDEBAR_TITLE = "sidebar_title"
DEFAULT_SIDEBAR_TITLE = "Kanban Home"
PANEL = "kanban-home"
SCRIPT = "/kanban_home/panel.js"


class BoardView(HomeAssistantView):
    url = "/api/kanban_home/boards"
    name = "api:kanban_home:boards"
    requires_auth = True

    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, DOMAIN)
        self.notifications = Notifications(hass, Store(hass, 1, DOMAIN + "_reminders"))
        self.state = None
        self.lock = asyncio.Lock()

    async def get(self, request):
        if self.state is None:
            return self.json_message("Integration disabled", 503)
        return self.json(self.state)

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
                await self.commit(boards, request['hass_user'].name or 'Home Assistant user')
            except (ValueError, OverflowError):
                return self.json_message("Invalid task schedule", 400)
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
        self.hass.bus.async_fire("kanban_home_changed", {"revision": updated["revision"]})
        self.notifications.changed(previous, boards)

    async def complete(self, key, event):
        boards = deepcopy(self.state["boards"])
        board, column, task = tasks_by_id(boards)[key]
        target = next((candidate for candidate in board["columns"] if completed(candidate)), None)
        if target is None or completed(column):
            return
        column["tasks"].remove(task)
        target["tasks"].append(task)
        await self.commit(boards, await self.actor(event, 'Companion app'))

    async def action(self, call):
        def find(items, value):
            matches = [item for item in items if value in (item["id"], item["name"])]
            if len(matches) != 1:
                raise ServiceValidationError("Specify a unique board or column name or ID")
            return matches[0]

        async with self.lock:
            if self.state is None:
                raise ServiceValidationError("Kanban Home is disabled")
            data = call.data
            boards = deepcopy(self.state["boards"])
            board = find(boards, data.get("board"))
            target = find(board["columns"], data.get("column"))
            if call.service == "create_task":
                task = {"id": uuid4().hex, "name": data.get("title"),
                        "priority": data.get("priority", "Medium"), "people": data.get("people", []),
                        **{field: data.get(field, "") for field in ("description", "due", "reminder", "repeat")}}
            else:
                for source in board["columns"]:
                    task = next((item for item in source["tasks"] if item["id"] == data.get("task_id")), None)
                    if task:
                        source["tasks"].remove(task)
                        break
                else:
                    raise ServiceValidationError("Unknown task ID")
            target["tasks"].append(task)
            try:
                validate(boards)
                await self.commit(boards, await self.actor(call, 'Automation'))
            except (ValueError, OverflowError) as error:
                raise ServiceValidationError("Invalid Kanban task or schedule") from error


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
    view = hass.data[DOMAIN]
    async with view.lock:
        state = await view.store.async_load()
        if state is None:
            state = initial_state()
            await view.store.async_save(state)
        validate(state["boards"])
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
    await panel_custom.async_register_panel(
        hass, frontend_url_path=PANEL, webcomponent_name=PANEL,
        sidebar_title=entry.options.get(CONF_SIDEBAR_TITLE, DEFAULT_SIDEBAR_TITLE),
        sidebar_icon="mdi:view-column-outline",
        module_url=SCRIPT,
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