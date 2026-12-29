from calendar import monthrange
from copy import deepcopy
from datetime import date, time, timedelta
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

    for board in items(boards, ("color", "columns"), 100):
        require(board["color"] in ("teal", "blue", "rose", "gold", "neutral"))
        for column in items(board["columns"], ("tasks",), 50, ("done",)):
            require(isinstance(column.get("done", False), bool))
            for task in items(column["tasks"], ("description", "priority", "due", "people"), 1000, ("repeat", "reminder")):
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
        following.update(id=uuid4().hex, due=next_due(task["due"], task["repeat"]))
        source["tasks"].append(following)
        task["repeat"] = ""