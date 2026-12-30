import asyncio
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from datetime import datetime
from copy import deepcopy
from unittest.mock import AsyncMock, MagicMock, Mock, patch


class View:
    def json(self, data):
        return 200, data

    def json_message(self, message, status):
        return status, message


class BoardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = Mock(data={})
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.hass.config.path = lambda *parts: str(Path(folder.name, *parts))
        self.hass.async_add_executor_job = asyncio.to_thread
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
            'homeassistant.components.conversation.agent_manager': Mock(get_agent_manager=lambda hass: hass.manager),
            'homeassistant.exceptions': Mock(ServiceValidationError=ValueError),
            'homeassistant.helpers.event': Mock(),
            'homeassistant.helpers.storage': Mock(Store=Mock(side_effect=[self.store, self.reminders])),
            'homeassistant.loader': Mock(async_get_integration=AsyncMock(return_value=Mock(manifest={"version": "0.6.0"}))),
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
        request = MagicMock(json=AsyncMock(return_value=deepcopy(self.data)))
        request.__getitem__.return_value.name = 'Alex'
        return await self.view.post(request)

    async def test_board_styles_labels_and_history(self):
        board = self.data['boards'][0]
        board.update(icon='garden', color='mint', background='javascript:invalid')
        task = self.columns[0]['tasks'][0]
        task['labels'] = [dict(name='Garden', color='lime')]
        self.assertEqual((await self.post())[0], 400)
        board['background'] = '/local/garden.jpg'
        self.data['activity'] = [{'actor': 'Forged'}]
        for revision, target in enumerate(self.columns):
            self.data['revision'] = revision
            if revision:
                target['tasks'].append(self.columns[revision - 1]['tasks'].pop())
            status, result = await self.post()
            self.assertEqual(status, 200)
        self.assertEqual([(row['action'], row['actor']) for row in result['activity']],
                         [('completed', 'Alex'), ('moved', 'Alex'), ('created', 'Alex')])

    async def test_uploaded_background_replacement(self):
        board = self.data['boards'][0]
        prefix = 'data:image/jpeg;base64,'
        for invalid in (prefix + '!', prefix + 'YWJj', prefix + 'A' * 350000, 'data:image/svg+xml,<svg/>'):
            board['background'] = invalid
            self.assertEqual((await self.post())[0], 400)
        board['background'] = prefix + '/9j/4AAQSkZJRgABAQAAAQABAAD/2Q=='
        status, saved = await self.post()
        self.assertEqual(status, 200)
        self.assertEqual(saved['boards'][0]['background'], board['background'])
        self.data['revision'] = saved['revision']
        board['background'] = 'https://example.org/new.jpg'
        self.assertEqual((await self.post())[0], 200)
        self.assertNotIn(prefix, str(self.store.async_save.await_args.args[0]))

    async def test_lock_requires_separate_unlock(self):
        board = self.data["boards"][0]
        board["locked"] = True
        status, saved = await self.post()
        self.assertEqual(status, 200)
        self.data["revision"] = saved["revision"]
        self.data["boards"] = []
        self.assertEqual((await self.post())[0], 400)
        self.data["boards"] = [board]
        with self.assertRaisesRegex(ValueError, "locked"):
            await self.view.action(Mock(service="create_task", data={"board": board["id"]}))
        board["locked"] = False
        board["blur"] = 10
        self.assertEqual((await self.post())[0], 400)
        del board["blur"]
        self.assertEqual((await self.post())[0], 200)

    async def test_private_files_comments_and_archive(self):
        self.data.update(taskId="task", comment="Ready", upload={"name": "photo.png", "data": "YWJj"})
        status, saved = await self.post()
        self.assertEqual(status, 200)
        self.data = deepcopy(saved)
        columns = self.data["boards"][0]["columns"]
        task = columns[0]["tasks"].pop()
        self.assertEqual(task["comments"][0]["author"], "Alex")
        key = task["files"][0]["id"]
        request = Mock(query={"file": key})
        self.assertEqual(await self.view.get(request), (200, {"data": "YWJj"}))
        task["comments"][0]["author"] = "Other"
        task["archived"] = True
        columns[-1]["tasks"].append(task)
        self.assertEqual((await self.post())[0], 400)
        task["comments"][0]["author"] = "Alex"
        status, saved = await self.post()
        self.assertEqual(status, 200)
        self.assertEqual((await self.view.get(request))[0], 200)
        self.data["revision"] = saved["revision"]
        columns[-1]["tasks"].clear()
        self.assertEqual((await self.post())[0], 200)
        self.assertEqual((await self.view.get(request))[0], 404)
        self.assertFalse((self.view.files.folder / key).exists())

    async def test_file_limit_and_failed_save_cleanup(self):
        self.data.update(taskId="task", upload={"name": "file", "data": b64encode(bytes(5242881)).decode()})
        self.assertEqual((await self.post())[0], 400)
        self.data["upload"]["data"] = b64encode(bytes(5242880)).decode()
        self.store.async_save.side_effect = OSError("full")
        with self.assertLogs(level="ERROR"):
            self.assertEqual((await self.post())[0], 500)
        self.assertEqual(list(self.view.files.folder.iterdir()), [])

    async def test_assist_commands(self):
        callbacks = {call.kwargs["sentences"][0]: call.kwargs["trigger_callback"]
                     for call in self.hass.manager.register_trigger.call_args_list}
        self.assertEqual(len(callbacks), 6)
        user = Mock()
        user.context.user_id = None
        result = Mock(entities={"kanban_board": Mock(text="household"), "kanban_task": Mock(text="Wash car")})
        add = callbacks["board {kanban_board} add {kanban_task}"]
        finish = callbacks["tablica {kanban_board} zakończ {kanban_task}"]
        listing = callbacks["tablica {kanban_board} pokaż zadania"]
        self.assertEqual(await add(user, result), "Added Wash car.")
        self.assertIn("Wash car", await listing(user, result))
        self.assertIn("Ukończono", await finish(user, result))
        self.assertNotIn("Wash car", await listing(user, result))
        await add(user, result)
        await add(user, result)
        self.assertNotIn("Ukończono", await finish(user, result))
        self.view.state["boards"][0]["locked"] = True
        self.assertIn("locked", await add(user, result))
        self.assertEqual(self.view.state["revision"], 4)

    async def test_rename_preserves_custom_titles_and_options(self):
        self.hass.config_entries.async_update_entry.side_effect = lambda entry, **changes: entry.configure_mock(**changes)
        for title, sidebar, expected_title, expected_sidebar in (
            ("Kanban Home", "Family", "SmartBoard Home", "Family"),
            ("Household", "Kanban Home", "Household", "SmartBoard Home"),
        ):
            await self.integration.async_unload_entry(self.hass, self.entry)
            self.entry.title = title
            self.entry.options = {"sidebar_title": sidebar, "notify_assignment": True}
            await self.integration.async_setup_entry(self.hass, self.entry)
            self.assertEqual(self.entry.title, expected_title)
            self.assertTrue(self.entry.options["notify_assignment"])
            self.assertEqual(self.register_panel.await_args.kwargs["sidebar_title"], expected_sidebar)

    async def test_panel_url_tracks_installed_version(self):
        self.assertEqual(self.register_panel.await_args.kwargs["module_url"], "/kanban_home/panel.js?v=0.6.0")
        await self.integration.async_unload_entry(self.hass, self.entry)
        updated = Mock(manifest={"version": "0.6.1"})
        with patch.object(self.integration, "async_get_integration", AsyncMock(return_value=updated)):
            await self.integration.async_setup_entry(self.hass, self.entry)
        self.assertEqual(self.register_panel.await_args.kwargs["module_url"], "/kanban_home/panel.js?v=0.6.1")

    async def test_move_and_reload(self):
        self.columns[1]['tasks'].append(self.columns[0]['tasks'].pop())
        self.columns.reverse()
        status, saved = await self.post()
        self.assertEqual(status, 200)
        self.assertEqual(saved['revision'], 1)
        self.assertEqual(saved['boards'], self.data['boards'])
        self.assertEqual(saved['activity'][0]['actor'], 'Alex')
        self.store.async_save.assert_awaited_with(saved)
        self.store.async_load.return_value = deepcopy(saved)
        self.assertEqual(self.register_panel.await_args.kwargs['sidebar_title'], 'SmartBoard Home')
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

    async def test_daily_summary(self):
        alerts = self.view.notifications
        alerts.options = {'person.alex': 'mobile_app_alex', 'person.sam': 'mobile_app_sam',
                          'summary_person.alex': '08:15'}
        self.hass.states.get.return_value.name = 'Alex'
        task = self.columns[0]['tasks'][0]
        self.columns[2]['tasks'].append(dict(task, id='finished', name='Finished'))
        self.columns[0]['tasks'].append(dict(task, id='other', name='Other', people=['person.sam']))
        self.data['boards'].append(dict(id='garden', name='Garden', color='mint', columns=[dict(
            id='outside', name='Open', tasks=[dict(task, id='late', name='Water', due='2027-01-03')])]))
        await self.post()
        notify = self.hass.services.async_call
        await alerts.check(datetime(2027, 1, 4, 8, 14), self.view)
        notify.assert_not_awaited()
        self.hass.services.has_service.return_value = False
        await alerts.check(datetime(2027, 1, 4, 8, 15), self.view)
        notify.assert_not_awaited()
        self.hass.services.has_service.return_value = True
        await alerts.check(datetime(2027, 1, 4, 8, 16), self.view)
        notify.assert_awaited_once()
        self.assertEqual(notify.await_args.args[:2], ('notify', 'mobile_app_alex'))
        payload = notify.await_args.args[2]
        self.assertEqual(payload['title'], 'Daily summary: Alex')
        self.assertEqual(payload['message'].splitlines(), ['2 open, 1 overdue, 1 due today',
                         '2027-01-03 | Garden: Water', '2027-01-04 | Household: Paint'])
        self.assertIn('person=person.alex', payload['data']['url'])
        alerts.sent = deepcopy(self.reminders.async_save.await_args.args[0])
        await alerts.check(datetime(2027, 1, 4, 12), self.view)
        notify.assert_awaited_once()
        await alerts.check(datetime(2027, 1, 5, 8, 15), self.view)
        self.assertEqual(notify.await_count, 2)

    async def test_phone_actions(self):
        alerts = self.view.notifications
        alerts.options = {'person.alex': 'mobile_app_alex', 'notify_assignment': True}
        await self.post()
        await asyncio.gather(*self.background)
        notify = self.hass.services.async_call
        handler = self.hass.bus.async_listen.call_args.args[1]
        actions = notify.await_args.args[2]['data']['actions']
        self.assertEqual([item['title'] for item in actions], ['Done', 'Snooze 15 min', 'Open'])
        await handler(Mock(data=actions[1]))
        await handler(Mock(data=actions[0]))
        self.assertEqual(self.view.state['revision'], 1)
        await alerts.check(datetime(2027, 1, 4, 8), self.view)
        self.assertEqual(notify.await_count, 1)
        alerts.snoozed['task', 'mobile_app_alex'] = 0
        await alerts.check(datetime(2027, 1, 4, 9), self.view)
        self.assertEqual(notify.await_count, 2)
        done = notify.await_args.args[2]['data']['actions'][0]
        await handler(Mock(data=done))
        await handler(Mock(data=done))
        self.assertEqual(self.view.state['revision'], 2)
        self.assertEqual(self.view.state['boards'][0]['columns'][2]['tasks'][0]['id'], 'task')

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
        self.assertIn('completed', [call.args[1].get('action') for call in self.hass.bus.async_fire.call_args_list])
        self.view.notifications.options = {'person.alex': 'mobile_app_alex'}
        await self.view.notifications.check(datetime(2028, 1, 31, 10), self.view)
        self.hass.services.async_call.assert_not_awaited()

    async def test_checklist_and_live_revision(self):
        task = self.columns[0]['tasks'][0]
        task.update(repeat='weekly', checklist=[{'name': 'Prep', 'done': 'yes'}])
        self.assertEqual((await self.post())[0], 400)
        task['checklist'][0]['done'] = True
        self.data['revision'] = (await self.post())[1]['revision']
        self.columns[2]['tasks'].append(self.columns[0]['tasks'].pop())
        status, saved = await self.post()
        self.assertEqual(status, 200)
        columns = saved['boards'][0]['columns']
        self.assertFalse(columns[0]['tasks'][0]['checklist'][0]['done'])
        self.assertTrue(columns[2]['tasks'][0]['checklist'][0]['done'])
        self.hass.bus.async_fire.assert_any_call('kanban_home_changed', {'revision': 2})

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