# Kanban Home

A shared sidebar board for Home Assistant. Create boards with different backgrounds, rename and reorder columns, and drag tasks between them. Open a task to edit its description, priority, due date, column or assigned `person.*` entities. On touchscreens, hold before dragging or use the column selector. Columns stack vertically in panels up to 640 pixels wide. On wider screens, columns sit side by side and wrap to the next row when space runs out.

Hold a task still for 750 ms until the red delete cue appears, then release to confirm or cancel deletion. A short tap opens the editor. Dragging or scrolling cancels the hold.

## Install

1. For a manual installation, copy the entire [kanban_home](custom_components/kanban_home) directory, including the bundled panel.js, to `/config/custom_components/kanban_home/` in Home Assistant. For Home Assistant Container, use the NAS folder mounted at `/config`.
2. Alternatively, once this repository is published with the built panel, open **Settings > Marketplace > Add from link** (Home Assistant 2026.11+) and add `https://github.com/Gurecki/Kanban-Board-HA` as an **Integration**. Install Kanban Home. On older versions use HACS custom repositories instead.
3. Restart Home Assistant. In **Settings > Devices & services > Add integration**, select **Kanban Home** and confirm. Refresh your browser to see the sidebar entry. No YAML or dashboard resource is needed.

The first installation starts with an empty Household board. All authenticated Home Assistant users can read, edit and delete all boards. Assignments are not access controls. Deleting a board or column deletes its contents. Data lives in Home Assistant's local `.storage/kanban_home` store; include it in backups. Removing the integration leaves the store intact.

Use Refresh to see other users' changes or tasks created by automations. Saves update the entire board collection. If another session has saved first, the outdated write is rejected. Note any unsaved edits, close the dialog, refresh and reapply them. After updating the integration, restart Home Assistant and refresh all open clients before editing tasks.

## Phone notifications

1. Sign in to the Home Assistant Companion App on each phone and allow notifications. Confirm its `notify.mobile_app_*` action works under **Developer tools > Actions**.
2. In **Settings > Devices & services > Kanban Home > Configure**, choose a phone for each `person.*` or leave it off. Enable **Also notify on new assignments** for immediate alerts. Submit to reload the integration.
3. Create an open task, assign the mapped person, set today's due date and choose a reminder time a few minutes ahead in Home Assistant's time zone. Tap the notification to open that board.

Notifications include board and task titles, which may appear on the lock screen. All board editors can trigger alerts to mapped people. The server checks every minute, including when browsers are closed. Missed reminders catch up only on the due date. Successful notify calls are recorded per task, phone and scheduled time in `.storage/kanban_home_reminders`. Delivery to the device depends on the Companion App.

## Recurring tasks

Set a due date and **Repeat** to Daily, Weekly or Monthly. Moving the task from an open column into a completed column keeps the completed task and creates one new task in the source column with the same assignees and reminder. Dates advance from the previous due date, clamping to the last day of shorter months. Existing columns named Done count as completed by default. Edit a column to change **Completed column**. Completed tasks are excluded from reminders and the dashboard card.

## Automations

Use **Kanban Home: Create task** in the automation editor or add this example to an automation's actions. Replace the board, column and person with your own. Board and column accept a unique exact name or ID.

```yaml
action: kanban_home.create_task
data:
	board: Household
	column: To do
	title: Clean the filter
	priority: High
	people: [person.alex]
	due: "{{ (now() + timedelta(days=1)).date().isoformat() }}"
	reminder: "09:00"
	repeat: monthly
```

Listen for `kanban_home_task` in **Developer tools > Events**. Filter triggers by `action` (`created`, `updated`, `moved`, `completed` or `deleted`). Events include `board`, `board_id`, `column`, `column_id`, `task_id`, `title`, `people`, `due` and `completed`. Use `kanban_home.move_task` with `board`, `column` and `task_id` to move an existing task. Recurrence emits a separate `created` event for the new task.

## Dashboard card

Add `/kanban_home/panel.js` as a **JavaScript module** under **Settings > Dashboards > Resources** (enable Advanced Mode if needed). Refresh the browser and add a manual card:

```yaml
type: custom:kanban-tasks-card
title: Household tasks
board: Household
overdue_only: false
```

Only `type` is required. Omit `board` for all boards, add `person: person.alex` to filter by assignee, or set `overdue_only: true` for overdue tasks. The card refreshes every minute. Select a task to open its board.

## Sidebar name

Go to **Settings > Devices & services > Kanban Home > Configure**, edit **Sidebar name**, and submit. This changes the sidebar label for all users without renaming boards or changing the panel URL. Enter `Kanban Home` to restore the default.

## Development

Use Node 22.12+ and Python 3.11+. The preview uses sample data and browser local storage. It saves schedule fields but does not run server-side recurrence, automations or phone notifications.

```sh
npm ci
npm run build
npm run preview
```

Rebuild after editing `src` and include the generated `custom_components/kanban_home/panel.js` when publishing. Run `python -m unittest discover -s tests` for backend tests with mocked Home Assistant interfaces.

For a live smoke test, install on a test instance, assign a task to an existing person, move it, restart Home Assistant and check the saved order and assignment. Disable and re-enable the integration and verify that the sidebar entry returns.