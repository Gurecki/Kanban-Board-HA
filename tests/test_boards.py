import asyncio
import sys
import unittest
from datetime import datetime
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
        self.reminders = Mock(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
        self.hass.services.async_call = AsyncMock()
        self.background = []
        self.hass.async_create_task = lambda coro: self.background.append(asyncio.create_task(coro))
        components = Mock()
        components.panel_custom.async_register_panel = AsyncMock()
        with patch.dict(sys.modules, {
            'homeassistant': Mock(), 'homeassistant.components': components,
            'homeassistant.components.http': Mock(HomeAssistantView=View),
            'homeassistant.exceptions': Mock(ServiceValidationError=ValueError),
            'homeassistant.helpers.event': Mock(),
            'homeassistant.helpers.storage': Mock(Store=Mock(side_effect=[self.store, self.reminders])),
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

    async def test_assignment_and_reminders(self):
        alerts = self.view.notifications
        alerts.options = {'person.alex': 'mobile_app_alex', 'notify_assignment': True}
        self.columns[0]['tasks'][0]['reminder'] = '09:00'
        await self.post()
        await asyncio.gather(*self.background)
        notify = self.hass.services.async_call
        self.assertEqual(notify.await_args.args[:2], ('notify', 'mobile_app_alex'))
        self.assertEqual(notify.await_args.args[2]['title'], 'New assignment')
        await alerts.check(datetime(2027, 1, 4, 8, 59), self.view)
        self.assertEqual(notify.await_count, 1)
        await alerts.check(datetime(2027, 1, 4, 9), self.view)
        self.assertEqual(notify.await_args.args[2]['title'], 'Task due today')
        self.reminders.async_load.return_value = deepcopy(self.reminders.async_save.await_args.args[0])
        self.store.async_load.return_value = deepcopy(self.view.state)
        self.entry.options = alerts.options
        await self.integration.async_unload_entry(self.hass, self.entry)
        alerts.sent = {}
        await self.integration.async_setup_entry(self.hass, self.entry)
        await alerts.check(datetime(2027, 1, 4, 10), self.view)
        self.assertEqual(notify.await_count, 2)

    async def test_missing_phone_retries_same_day_only(self):
        alerts = self.view.notifications
        alerts.options = {'person.alex': 'mobile_app_shared', 'person.sam': 'mobile_app_shared'}
        self.columns[0]['tasks'][0]['reminder'] = '09:00'
        await self.post()
        self.hass.services.has_service.return_value = False
        await alerts.check(datetime(2027, 1, 4, 9), self.view)
        self.hass.services.async_call.assert_not_awaited()
        self.hass.services.has_service.return_value = True
        await alerts.check(datetime(2027, 1, 4, 9, 1), self.view)
        await alerts.check(datetime(2027, 1, 5, 10), self.view)
        self.hass.services.async_call.assert_awaited_once()

    async def test_invalid_schedule_does_not_commit(self):
        task = self.columns[0]['tasks'][0]
        for invalid in [{'repeat': 'hourly'}, {'repeat': 'daily', 'due': ''},
                        {'reminder': '25:00'}, {'reminder': '08:00', 'people': []}]:
            with self.subTest(invalid=invalid), patch.dict(task, invalid):
                self.assertEqual((await self.post())[0], 400)
        self.hass.bus.async_fire.assert_not_called()
        self.assertEqual(self.view.state['revision'], 0)

    async def test_actions_and_recurrence(self):
        data = dict(board='Household', column='To do', title='Filter', repeat='monthly',
                    due='2028-01-31', people=['person.alex'], reminder='08:00')
        await self.view.action(Mock(service='create_task', data=data))
        event = self.hass.bus.async_fire.call_args.args[1]
        self.assertEqual(event['action'], 'created')
        move = dict(board='Household', column='Done', task_id=event['task_id'])
        await self.view.action(Mock(service='move_task', data=move))
        columns = self.view.state['boards'][0]['columns']
        self.assertEqual(columns[0]['tasks'][0]['due'], '2028-02-29')
        self.assertEqual(columns[2]['tasks'][0]['repeat'], '')
        self.assertIn('completed', [call.args[1]['action'] for call in self.hass.bus.async_fire.call_args_list])
        self.view.notifications.options = {'person.alex': 'mobile_app_alex'}
        await self.view.notifications.check(datetime(2028, 1, 31, 10), self.view)
        self.hass.services.async_call.assert_not_awaited()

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