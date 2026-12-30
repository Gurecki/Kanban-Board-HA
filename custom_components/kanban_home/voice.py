from copy import deepcopy
from functools import partial
from uuid import uuid4

from homeassistant.components.conversation.agent_manager import get_agent_manager

from .model import completed


SENTENCES = {
    "en": {
        "add": "board {kanban_board} add {kanban_task}",
        "complete": "board {kanban_board} complete {kanban_task}",
        "list": "board {kanban_board} list tasks",
    },
    "pl": {
        "add": "tablica {kanban_board} dodaj {kanban_task}",
        "complete": "tablica {kanban_board} zakończ {kanban_task}",
        "list": "tablica {kanban_board} pokaż zadania",
    },
}


def register_voice(hass, entry, view):
    manager = get_agent_manager(hass)
    for language, commands in SENTENCES.items():
        for command, sentence in commands.items():
            entry.async_on_unload(manager.register_trigger(
                sentences=[sentence], trigger_callback=partial(handle, view, language, command)
            ))


async def handle(view, language, command, user_input, result):
    pl = language == "pl"
    name = result.entities["kanban_board"].text.strip().casefold()
    async with view.lock:
        if view.state is None:
            return "SmartBoard Home jest wyłączony." if pl else "SmartBoard Home is disabled."
        boards = deepcopy(view.state["boards"])
        matches = [board for board in boards if board["name"].strip().casefold() == name]
        if len(matches) != 1:
            return "Podaj jednoznaczną nazwę tablicy." if pl else "Please use a unique board name."
        board = matches[0]
        columns = board["columns"]
        tasks = [task for column in columns if not completed(column) for task in column["tasks"]]
        if command == "list":
            if not tasks:
                return "Brak otwartych zadań." if pl else "No open tasks."
            titles = ", ".join(task["name"] for task in tasks[:5])
            return f"Otwarte zadania: {len(tasks)}. {titles}." if pl else f"{len(tasks)} open: {titles}."
        if board.get("locked"):
            return "Tablica jest zablokowana." if pl else "The board is locked."
        title = result.entities["kanban_task"].text.strip()
        if command == "add":
            target = next((column for column in columns if not completed(column)), None)
            if not target or len(target["tasks"]) >= 1000 or not 0 < len(title) <= 150:
                return "Nie można dodać zadania." if pl else "Cannot add this task to an open column."
            target["tasks"].append(dict(id=uuid4().hex, name=title, description="", due="",
                                        priority="Medium", people=[]))
            await view.commit(boards, await view.actor(user_input, "Assist"))
            return f"Dodano: {title}." if pl else f"Added {title}."
        found = [task for task in tasks if task["name"].strip().casefold() == title.casefold()]
        if len(found) != 1:
            return "Podaj nazwę jednego otwartego zadania." if pl else "Name exactly one open task."
        if not any(completed(column) for column in columns):
            return "Brak kolumny ukończonych zadań." if pl else "No completed column is configured."
        await view.complete(found[0]["id"], user_input, "Assist")
        return f"Ukończono: {title}." if pl else f"Completed {title}."
