from re import fullmatch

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
        return self.async_create_entry(title=DEFAULT_SIDEBAR_TITLE, data={})


class KanbanOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            title = user_input[CONF_SIDEBAR_TITLE].strip()
            if not title:
                errors[CONF_SIDEBAR_TITLE] = "empty_title"
            options = {**user_input, CONF_SIDEBAR_TITLE: title}
            for key, value in user_input.items():
                if key.startswith('summary_person.'):
                    options[key] = value.strip().lower()
                    if not fullmatch(r'off|(?:[01][0-9]|2[0-3]):[0-5][0-9]', options[key]):
                        errors[key] = 'invalid_summary_time'
            if not errors:
                return self.async_create_entry(title="", data=options)

        options = user_input if user_input is not None else self.config_entry.options
        current = options.get(CONF_SIDEBAR_TITLE, DEFAULT_SIDEBAR_TITLE)
        fields = {
            schema.Required(CONF_SIDEBAR_TITLE, default=current): str,
            schema.Required("notify_assignment", default=options.get("notify_assignment", False)): bool,
        }
        services = self.hass.services.async_services().get("notify", {})
        phones = {name for name in services if name.startswith("mobile_app_")}
        people = set(self.hass.states.async_entity_ids("person"))
        people.update(key for key in options if key.startswith("person."))
        for person in sorted(people):
            selected = options.get(person, "off")
            choices = ["off", *sorted(phones | ({selected} if selected != "off" else set()))]
            fields[schema.Required(person, default=selected)] = schema.In(choices)
            summary = f'summary_{person}'
            fields[schema.Required(summary, default=options.get(summary, 'off'))] = str
        return self.async_show_form(
            step_id="init",
            data_schema=schema.Schema(fields),
            errors=errors,
        )