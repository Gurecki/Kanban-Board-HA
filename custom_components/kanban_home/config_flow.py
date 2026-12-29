try:
    import probatio as schema
except ImportError:
    import voluptuous as schema

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback

from . import CONF_SIDEBAR_TITLE, DEFAULT_SIDEBAR_TITLE, DOMAIN


class KanbanFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return KanbanOptionsFlow()

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Kanban Home", data={})


class KanbanOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            title = user_input[CONF_SIDEBAR_TITLE].strip()
            if title:
                return self.async_create_entry(title="", data={CONF_SIDEBAR_TITLE: title})
            errors[CONF_SIDEBAR_TITLE] = "empty_title"

        current = self.config_entry.options.get(CONF_SIDEBAR_TITLE, DEFAULT_SIDEBAR_TITLE)
        return self.async_show_form(
            step_id="init",
            data_schema=schema.Schema({schema.Required(CONF_SIDEBAR_TITLE, default=current): str}),
            errors=errors,
        )