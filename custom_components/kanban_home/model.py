from base64 import b64decode
from calendar import monthrange
from copy import deepcopy
from datetime import date, datetime, time, timedelta, timezone
from re import fullmatch
from urllib.parse import urlsplit
from uuid import uuid4


def initial_state():
    return {"revision": 0, "boards": [{
        "id": uuid4().hex, "name": "Household", "color": "teal",
        "columns": [{"id": uuid4().hex, "name": name, "tasks": []}
                    for name in ("To do", "In progress", "Done")],
    }]}


def require(condition):
    if not condition:
        raise ValueError("Invalid board data")


def validate(boards):
    seen = set()

    def items(values, fields, limit, optional=()):
        require(isinstance(values, list) and len(values) <= limit)
        for item in values:
            required = {"id", "name", *fields}
            require(isinstance(item, dict) and required <= item.keys() <= required.union(optional))
            key = item["id"]
            require(isinstance(key, str) and 0 < len(key) <= 64 and key not in seen)
            seen.add(key)
            name = item["name"]
            require(isinstance(name, str) and name.strip() and len(name) <= 150)
            yield item

    colors = ("teal", "blue", "rose", "gold", "neutral", "mint", "violet", "coral", "sky", "lime")
    icons = ("board", "home", "garden", "shopping", "work", "heart", "star", "tools")
    for board in items(boards, ("color", "columns"), 100, ("icon", "background", "opacity", "blur", "locked")):
        require(board["color"] in colors)
        require(board.get("icon", "board") in icons)
        require(isinstance(board.get("locked", False), bool))
        for field, maximum in (("opacity", 100), ("blur", 24)):
            value = board.get(field, 0)
            require(type(value) is int and 0 <= value <= maximum)
        image = board.get("background", "")
        require(isinstance(image, str))
        if image.startswith("data:image/jpeg;base64,"):
            require(len(image) <= 350000)
            jpeg = b64decode(image.split(",", 1)[1], validate=True)
            require(jpeg.startswith(b"\xff\xd8\xff") and jpeg.endswith(b"\xff\xd9"))
        elif image:
            require(len(image) <= 2048 and "\\" not in image)
            parts = urlsplit(image)
            require(image.startswith("/local/") or (parts.scheme == "https" and parts.hostname and not parts.username))
        for column in items(board["columns"], ("tasks",), 50, ("done", "color", "icon")):
            require(isinstance(column.get("done", False), bool))
            require(column.get("color", "") in ("", *colors) and column.get("icon", "") in ("", *icons))
            for task in items(column["tasks"], ("description", "priority", "due", "people"), 1000,
                              ("repeat", "reminder", "checklist", "labels", "archived", "comments", "files")):
                require(isinstance(task.get("archived", False), bool))
                require(not task.get("archived") or completed(column))
                comments = task.get("comments", [])
                require(isinstance(comments, list) and len(comments) <= 500)
                for comment in comments:
                    require(isinstance(comment, dict) and comment.keys() == {"author", "at", "text"})
                    require(all(isinstance(value, str) and value.strip() for value in comment.values()))
                    require(len(comment["text"]) <= 2000)
                files = task.get("files", [])
                require(isinstance(files, list) and len(files) <= 30)
                for file in files:
                    require(isinstance(file, dict) and file.keys() == {"id", "name"})
                    require(isinstance(file["id"], str) and fullmatch("[0-9a-f]{32}", file["id"]))
                    require(isinstance(file["name"], str) and 0 < len(file["name"]) <= 255)
                labels = task.get("labels", [])
                require(isinstance(labels, list) and len(labels) <= 12)
                for label in labels:
                    require(isinstance(label, dict) and label.keys() == {"name", "color"})
                    require(isinstance(label["name"], str) and label["name"].strip() and len(label["name"]) <= 32)
                    require(label["color"] in colors)
                checklist = task.get("checklist", [])
                require(isinstance(checklist, list) and len(checklist) <= 100)
                for step in checklist:
                    require(isinstance(step, dict) and step.keys() == {"name", "done"})
                    require(isinstance(step["name"], str) and step["name"].strip() and len(step["name"]) <= 150)
                    require(isinstance(step["done"], bool))
                require(isinstance(task["description"], str) and len(task["description"]) <= 10000)
                require(task["priority"] in ("Low", "Medium", "High"))
                people = task["people"]
                require(isinstance(people, list) and len(people) <= 100)
                require(all(isinstance(person, str) and person.startswith("person.")
                            and len(person) <= 255 for person in people))
                due = task["due"]
                require(isinstance(due, str) and (not due or date.fromisoformat(due).isoformat() == due))
                repeat = task.get("repeat", "")
                reminder = task.get("reminder", "")
                require(repeat in ("", "daily", "weekly", "monthly"))
                require(isinstance(reminder, str) and (not reminder or
                        time.fromisoformat(reminder).isoformat(timespec="minutes") == reminder and len(reminder) == 5))
                require(due or not (repeat or reminder))
                require(not reminder or people)


def completed(column):
    return column.get("done", column["name"].strip().casefold() == "done")


def tasks_by_id(boards):
    return {task["id"]: (board, column, task) for board in boards
            for column in board["columns"] for task in column["tasks"]}


def activity(state, boards, actor):
    before = tasks_by_id(state['boards'])
    after = tasks_by_id(boards)
    timestamp = datetime.now(timezone.utc).isoformat()
    changes = []
    for key, (board, column, task) in after.items():
        old = before.get(key)
        if not old:
            action = 'created'
        elif bool(task.get("archived")) != bool(old[2].get("archived")):
            action = 'archived' if task.get("archived") else 'restored'
        elif completed(column) and not completed(old[1]):
            action = 'completed'
        elif old[1]['id'] != column['id']:
            action = 'moved'
        elif task != old[2]:
            action = 'edited'
        else:
            continue
        changes.append(dict(board=board['id'], task=key, name=task['name'], actor=actor,
                            action=action, column=column['name'], at=timestamp))
    remaining = {board['id'] for board in boards}
    return (changes + [entry for entry in state.get('activity', []) if entry['board'] in remaining])[:500]


def next_due(due, repeat):
    current = date.fromisoformat(due)
    if repeat == "monthly":
        month = current.month % 12 + 1
        year = current.year + (month == 1)
        return date(year, month, min(current.day, monthrange(year, month)[1])).isoformat()
    return (current + timedelta(days=7 if repeat == "weekly" else 1)).isoformat()


def apply_recurrence(previous, boards):
    before = tasks_by_id(previous)
    for key, (board, column, task) in tasks_by_id(boards).items():
        if not task.get("repeat") or not completed(column) or key not in before:
            continue
        old_column = before[key][1]
        if completed(old_column) or old_column["id"] == column["id"]:
            continue
        source = next((item for item in board["columns"] if item["id"] == old_column["id"] and not completed(item)), None)
        require(source is not None)
        following = deepcopy(task)
        following.pop("files", None)
        following.pop("comments", None)
        following.update(id=uuid4().hex, due=next_due(task["due"], task["repeat"]))
        for step in following.get("checklist", []):
            step["done"] = False
        source["tasks"].append(following)
        task["repeat"] = ""