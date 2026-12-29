import asyncio
import sys
import unittest
from copy import deepcopy
from unittest.mock import AsyncMock, Mock, patch


class View:
    def json(self, data):
        return 200, data

    def json_message(self, message, status):
        return status, message


class BoardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = Mock(data={})
        self.hass.http.async_register_static_paths = AsyncMock()
        self.store = Mock(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
        components = Mock()
        components.panel_custom.async_register_panel = AsyncMock()
        with patch.dict(sys.modules, {
            'homeassistant': Mock(), 'homeassistant.components': components,
            'homeassistant.components.http': Mock(HomeAssistantView=View),
            'homeassistant.helpers.storage': Mock(Store=Mock(return_value=self.store)),
        }):
            from custom_components import kanban_home
            self.integration = kanban_home
        await self.integration.async_setup(self.hass, {})
        self.entry = Mock(options={})
        self.register_panel = components.panel_custom.async_register_panel
        await self.integration.async_setup_entry(self.hass, self.entry)
        self.view = self.hass.data['kanban_home']
        self.data = deepcopy((await self.view.get(None))[1])
        self.columns = self.data['boards'][0]['columns']
        self.columns[0]['tasks'].append(dict(id='task', name='Paint', due='2027-01-04',
            description='Two coats', priority='High', people=['person.alex', 'person.sam']))

    async def post(self):
        return await self.view.post(Mock(json=AsyncMock(return_value=deepcopy(self.data))))

    async def test_move_and_reload(self):
        self.columns[1]['tasks'].append(self.columns[0]['tasks'].pop())
        self.columns.reverse()
        status, saved = await self.post()
        self.assertEqual(status, 200)
        self.assertEqual(saved, {**self.data, 'revision': 1})
        self.store.async_save.assert_awaited_with(saved)
        self.store.async_load.return_value = deepcopy(saved)
        self.assertEqual(self.register_panel.await_args.kwargs['sidebar_title'], 'Kanban Home')
        self.entry.options = {'sidebar_title': 'Family tasks'}
        await self.integration.async_unload_entry(self.hass, self.entry)
        self.assertEqual((await self.view.get(None))[0], 503)
        await self.integration.async_setup_entry(self.hass, self.entry)
        self.assertEqual(self.register_panel.await_args.kwargs['sidebar_title'], 'Family tasks')
        self.assertEqual(self.register_panel.await_args.kwargs['frontend_url_path'], 'kanban-home')
        self.assertEqual(await self.view.get(None), (200, saved))

    async def test_concurrent_writes(self):
        results = await asyncio.gather(self.post(), self.post())
        self.assertEqual(sorted(status for status, data in results), [200, 409])

    async def test_reject_invalid_data(self):
        task = self.columns[0]['tasks'][0]
        for field, invalid in [('due', '2027-02-29'), ('id', self.columns[0]['id']),
                               ('name', ' '), ('people', ['sensor.temp']), ('priority', 'Bad')]:
            with self.subTest(field=field), patch.dict(task, {field: invalid}):
                self.assertEqual((await self.post())[0], 400)
        self.assertEqual(self.store.async_save.await_count, 1)

    async def test_failed_write_keeps_previous_revision(self):
        self.store.async_save.side_effect = OSError('disk unavailable')
        with self.assertLogs('custom_components.kanban_home', level='ERROR'):
            self.assertEqual((await self.post())[0], 500)
        self.assertEqual((await self.view.get(None))[1]['revision'], 0)