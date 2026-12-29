# Kanban Home

A shared sidebar board for Home Assistant. Create boards with different backgrounds, rename and reorder columns, and drag tasks between them. Open a task to edit its description, priority, due date, column or assigned `person.*` entities. On touchscreens, hold before dragging or use the column selector. Columns stack vertically in panels up to 640 pixels wide. On wider screens, columns sit side by side and wrap to the next row when space runs out.

## Install

1. For a manual installation, copy the entire [kanban_home](custom_components/kanban_home) directory, including the bundled panel.js, to `/config/custom_components/kanban_home/` in Home Assistant. For Home Assistant Container, use the NAS folder mounted at `/config`.
2. Alternatively, once this repository is published with the built panel, add `https://github.com/Gurecki/Kanban-Board-HA` to HACS as a custom repository of type **Integration** and download Kanban Home.
3. Restart Home Assistant. In **Settings > Devices & services > Add integration**, select **Kanban Home** and confirm. Refresh your browser to see the sidebar entry. No YAML or dashboard resource is needed.

The first installation starts with an empty Household board. All authenticated Home Assistant users can read, edit and delete all boards. Assignments are not access controls. Deleting a board or column deletes its contents. Data lives in Home Assistant's local `.storage/kanban_home` store; include it in backups. Removing the integration leaves the store intact.

Use Refresh to see other users' changes. Saves update the entire board collection. If another session has saved first, the outdated write is rejected. Note any unsaved edits, close the dialog, refresh and reapply them. Phase 1 does not send reminders or automate tasks.

## Sidebar name

Go to **Settings > Devices & services > Kanban Home > Configure**, edit **Sidebar name**, and submit. This changes the sidebar label for all users without renaming boards or changing the panel URL. Enter `Kanban Home` to restore the default.

## Development

Use Node 22.12+ and Python 3.11+. The preview uses sample data and browser local storage, not your Home Assistant instance.

```sh
npm ci
npm run build
npm run preview
```

Rebuild after editing `src` and include the generated `custom_components/kanban_home/panel.js` when publishing. Run `python -m unittest discover -s tests` for backend tests with mocked Home Assistant interfaces.

For a live smoke test, install on a test instance, assign a task to an existing person, move it, restart Home Assistant and check the saved order and assignment. Disable and re-enable the integration and verify that the sidebar entry returns.