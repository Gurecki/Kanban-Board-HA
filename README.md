# SmartBoard Home

Previously called Kanban Home. Update the existing integration in place. The `kanban_home` identifier, stored boards, attachments, automations and dashboard links stay the same. Custom sidebar names are preserved.

A shared sidebar board for Home Assistant. Create boards with different backgrounds, rename and reorder columns, and drag tasks between them. Open a task to edit its description, priority, due date, column or assigned `person.*` entities. In panels up to 640 pixels wide, swipe sideways to change columns and vertically to scroll inside a column. Wider panels wrap columns to the next row. Switching boards remembers scroll positions while the panel stays open.

On a phone, tap a task to edit it, use the buttons below it to complete, archive, edit or delete it, or change its column in the editor. To drag, briefly hold the grip at the top right. Hold the card itself still for 750 ms until the red delete cue appears, then release to confirm or cancel deletion. Scrolling cancels the hold.

## Locks, collaboration and archive

- Select the padlock next to the board name to make it read-only for everyone. Any signed-in household member can unlock it after confirmation. Locks also block automation edits, Assist changes and completion from phone notifications. This is protection against accidents, not a permission system.
- Open a task, enter a comment or choose a file, then save. Comments show the Home Assistant user's display name and time. Add one file per save (up to 5 MiB per file, 30 files and 500 comments per task). Click the filename to download or **View** to preview supported photos. Check **Remove** and save to delete a file. Files are shared with all authenticated Home Assistant users, not published under `/local/`. Only open files you trust.
- Open tasks past their due date are highlighted using Home Assistant's time zone. **Hide done** collapses completed columns and hides completed tasks in List and Calendar. **Show done** reverses it.
- Choose **Archive** on a completed task, or open the Archive view and choose **Archive all completed tasks** (includes filtered-out tasks). **Restore** returns a task to its completed column. Archive preserves comments and files. Deleting a task, column or board removes its attachments, including those on archived tasks. Copies and new recurring tasks start without previous comments or files.

## My tasks and checklists

Choose **My tasks** to see tasks assigned to your linked Home Assistant person, including shared assignments. If unavailable, link your user account to a person in **Settings > People**. Choose another person to filter by them, or **All tasks** to clear the filter. New tasks default to the selected person. Filtering does not restrict access.

Open a task and choose **Add step** to add up to 100 checklist items. Check, rename or remove steps and save changes. The task shows completed steps and a progress bar. Finishing every step does not automatically move a task. Recurring copies start with all steps unchecked.

## Views and customization

Use the view buttons to switch between **Board**, **List**, **Calendar**, **Activity** and **Archive**. Collapse or expand a column with its chevron. List sorts tasks by due date and shows the number of matching tasks. In panels at least 900 pixels wide, it aligns task names, columns, priorities, due dates and assignees in separate columns. Narrower panels show details under each title. Calendar shows daily counts; select a date to open its agenda or add a task for that date. Undated tasks appear below the agenda. The person filter applies to all views except Activity.

Edit the board to choose one of eight icons, ten colors and an optional background. Upload a JPEG, PNG or WebP from your device. The browser resizes and compresses it to JPEG before saving it with the shared board. Saving a replacement discards the previous upload. To remove it without replacing it, uncheck **Keep current upload unless replaced** and save.

Alternatively, enter an HTTPS image URL or a path such as `/local/garden.jpg` for a file in `/config/www/`. Each viewer's browser contacts the URL host. Home Assistant serves `/local/` files publicly, so avoid private images. Clearing a link removes it from the board without deleting the source file.

Preview the background and adjust its opacity and blur before saving. The title bar adapts to light and dark images; for external images that block color sampling, it uses the theme's opaque background. Edit a column to choose its color and icon.

Deleting a board requires two confirmations. Cancel either one to keep the board and its contents.

Choose **Shopping**, **Cleaning**, **Garden**, **Work** or create a label with a name, color and the plus button. A task can have up to 12 labels. Custom labels in use are available on other tasks on the same board. The copy icon at the bottom of an existing task creates a new task from the current form, including assignments, checklist progress, reminders and repeats. The original stays unchanged. Assignment notifications can fire for the copy.

**Activity** shows creation, edits, moves, completions, archiving and restoration. The most recent 500 entries are stored across all boards. Entries include the Home Assistant display name when available, otherwise a source such as **Automation** or **Companion app**. History is shared, not filtered by assignee. Deleting a task does not remove its past entries; deleting the board removes its history. Activity and Archive use full-width columns on wide screens and compact rows on smaller screens.

## Calendar export

Save a task with a due date, reopen it and expand **Add to calendar**. Choose one option:

- **Open in Google Calendar** opens a prefilled event for review. Save it in Google Calendar. No Home Assistant calendar setup is needed.
- For direct creation, configure a writable [Google Calendar](https://www.home-assistant.io/integrations/google/) or [Local Calendar](https://www.home-assistant.io/integrations/local_calendar/) under **Settings > Devices & services**. Select the calendar in the task and choose **Add event**. This uses Home Assistant's `calendar.create_event` action.

Both options export only the saved title and due date as a single all-day event. This is a one-time export, not two-way sync. Later edits, repeats and deletions do not update the event. Exporting again can create a duplicate.

## Install

1. For a manual installation, copy the entire [kanban_home](custom_components/kanban_home) directory, including the bundled panel.js, to `/config/custom_components/kanban_home/` in Home Assistant. For Home Assistant Container, use the NAS folder mounted at `/config`.
2. Alternatively, once this repository is published with the built panel, open **Settings > Marketplace > Add from link** (Home Assistant 2026.11+) and add `https://github.com/Gurecki/Kanban-Board-HA` as an **Integration**. Install SmartBoard Home. On older versions use HACS custom repositories instead.
3. Restart Home Assistant. In **Settings > Devices & services > Add integration**, select **SmartBoard Home** and confirm. Refresh your browser to see the sidebar entry. No YAML or dashboard resource is needed.

The first installation starts with an empty Household board. All authenticated Home Assistant users can read, unlock, edit and delete boards. Assignments are not access controls. Back up both `.storage/kanban_home` and `.storage/kanban_home_files/` together. Removing the integration leaves stored data intact.

The panel and dashboard card listen for `kanban_home_changed` events and check for missed updates every minute. Incoming changes wait while you edit or drag. If another session saves first, an outdated save is rejected. Note your unsaved edits, close the dialog to load the latest revision, then reapply them. After updating the integration, restart Home Assistant and refresh all open clients before editing tasks.

## Built-in Assist: English and Polish

**Start by typing, not speaking.** This tests the board and conversation agent separately from microphone and transcription problems. SmartBoard Home registers its sentences automatically. No intent YAML, entity exposure, cloud account or LLM is needed for typed commands.

1. Install the complete updated integration, restart Home Assistant and refresh the page. Create an unlocked board called **Dom**, leaving its default columns in place.
2. Open **Settings > Voice assistants**. Edit an assistant or select **Add assistant**. Set **Language** to **Polish** and **Conversation agent** to **Home Assistant**. Save. For English, create a second assistant with **English** and the same agent.
3. Open **Assist** from the dashboard, select the matching assistant and use the keyboard. Try the three sentences in one language, in order:

| Action | English | Polish |
| --- | --- | --- |
| Create | `Board Dom add buy milk` | `Tablica Dom dodaj kup mleko` |
| List | `Board Dom list tasks` | `Tablica Dom pokaż zadania` |
| Complete | `Board Dom complete buy milk` | `Tablica Dom zakończ kup mleko` |

4. Confirm the task appeared in the first open column and then moved to the first completed column. Substitute your actual board name for **Dom**. Listing reports the open count and first five titles. Completion requires a unique open title on that board. Matching ignores case but does not translate titles. For example, if you added `kup mleko`, use that title even with `complete`.
5. Once typing works, configure **Speech-to-text** and **Text-to-speech** in the same assistant for the chosen language. For local Home Assistant OS, install and start **Whisper** and **Piper** under **Settings > Apps**, then add the discovered Wyoming services in **Settings > Devices & services**. Choose Whisper for input and a matching Piper voice for output. Use open-ended dictation rather than a fixed vocabulary for new task titles. Home Assistant's cloud speech services are another option. In the Companion App, allow microphone access, open Assist and speak the same sentence.

**Troubleshooting:** If Assist does not recognize typed commands, verify the selected agent, restart after the update and check **Settings > System > Logs** for SmartBoard Home errors. If it recognizes a command but cannot match a board or task, check spelling, duplicate names, the lock, and whether a column is marked completed. If typing works but speaking fails, check the recognized text for "Board" (English) or "Tablica" (Polish), followed by the board name. See [Home Assistant's local voice setup](https://www.home-assistant.io/voice_control/voice_remote_local_assistant/).

Anyone with access to a configured voice device may be able to hear open task titles and add or complete tasks. Voice cannot unlock or delete boards.

## Phone notifications

1. Sign in to the Home Assistant Companion App on each phone and allow notifications. Confirm its `notify.mobile_app_*` action works under **Developer tools > Actions**.
2. In **Settings > Devices & services > SmartBoard Home > Configure**, choose a phone for each `person.*` or leave it off. Enable **Also notify on new assignments** for immediate alerts. Submit to reload the integration.
3. Create an open task, assign the mapped person, set today's due date and choose a reminder time a few minutes ahead in Home Assistant's time zone. Tap the notification to open that board.

Notifications include board and task titles, which may appear on the lock screen. All board editors can trigger alerts to mapped people. The server checks every minute, including when browsers are closed. Missed reminders catch up only on the due date. Successful notify calls are recorded per task, phone and scheduled time in `.storage/kanban_home_reminders`. Delivery to the device depends on the Companion App.

Expand a notification for **Done**, **Snooze 15 min** and **Open**. Done moves the task to the first completed column and is only offered when one exists. Snooze sends a follow-up on the next minute check after 15 minutes, without changing the task's due date. Open takes you to the board. Done and Snooze are single-use alternatives per notification, expire after 24 hours and require the task to still be open and assigned to the phone. Pending buttons and snoozes are cleared on integration reload or restart. Regular due-date reminders survive restarts.

## Daily summaries

In **Settings > Devices & services > SmartBoard Home > Configure**, choose a Companion App phone for each person who wants a summary. In the summary field below their phone, enter a 24-hour time such as `08:00` in Home Assistant's time zone. Enter `off` (the default) to disable just that person's summary. Assignment alerts and task reminders are independent.

Each summary counts open, overdue and due-today assignments across all boards, including shared tasks. It lists up to five tasks by earliest due date, then highest priority, with undated tasks last. Tap the notification to open the first listed board filtered to the recipient. No notification is sent if there are no open tasks at the daily check.

The scheduler checks every minute and catches up after the chosen time on the same day. Unavailable phones are retried. Successful delivery to the notification service is recorded per person and date to avoid duplicates after a restart.

## Recurring tasks

Set a due date and **Repeat** to Daily, Weekly or Monthly. Moving the task from an open column into a completed column keeps the completed task and creates one new task in the source column with the same assignees and reminder. Dates advance from the previous due date, clamping to the last day of shorter months. Existing columns named Done count as completed by default. Edit a column to change **Completed column**. Completed tasks are excluded from reminders and the dashboard card.

## Automations

Use **SmartBoard Home: Create task** in the automation editor or add this example to an automation's actions. Replace the board, column and person with your own. Board and column accept a unique exact name or ID.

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

Only `type` is required. Omit `board` for all boards, add `person: person.alex` to filter by assignee, or set `overdue_only: true` for overdue tasks. Select a task to open its board.

## Sidebar name

Go to **Settings > Devices & services > SmartBoard Home > Configure**, edit **Sidebar name**, and submit. This changes the sidebar label for all users without renaming boards or changing the panel URL. Enter `SmartBoard Home` to restore the default.

## Development

Use Node 22.12+ and Python 3.11+. The preview uses sample data, browser local storage and Cache Storage for attachments. It saves schedule fields but does not run server-side recurrence, automations, Assist or phone notifications.

```sh
npm ci
npm run build
npm run preview
```

Rebuild after editing `src` and include the generated `custom_components/kanban_home/panel.js` when publishing. Bump `version` in `manifest.json` for each release. The sidebar loads `panel.js?v=<version>` so a new version gets a fresh browser cache entry. If you manually registered the dashboard resource, update its URL to match the new version as well. Run `python -m unittest discover -s tests` for backend tests with mocked Home Assistant interfaces.

For a live smoke test, install on a test instance, assign a task to an existing person, move it, restart Home Assistant and check the saved order and assignment. Disable and re-enable the integration and verify that the sidebar entry returns.