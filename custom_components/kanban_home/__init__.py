import asyncio
import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.helpers.storage import Store

from .model import initial_state, validate

DOMAIN = "kanban_home"
CONF_SIDEBAR_TITLE = "sidebar_title"
DEFAULT_SIDEBAR_TITLE = "Kanban Home"
PANEL = "kanban-home"
SCRIPT = "/kanban_home/panel.js"


class BoardView(HomeAssistantView):
    url = "/api/kanban_home/boards"
    name = "api:kanban_home:boards"
    requires_auth = True

    def __init__(self, store):
        self.store = store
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
            updated = {"revision": data["revision"] + 1, "boards": boards}
            try:
                await self.store.async_save(updated)
            except Exception:
                logging.getLogger(__name__).exception("Failed to persist boards")
                return self.json_message("Save failed", 500)
            self.state = updated
            return self.json(updated)


async def async_setup(hass, config):
    view = BoardView(Store(hass, 1, DOMAIN))
    hass.data[DOMAIN] = view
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
    frontend.async_remove_panel(hass, PANEL)
    return True