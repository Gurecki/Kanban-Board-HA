from datetime import date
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

    def items(values, fields, limit):
        require(isinstance(values, list) and len(values) <= limit)
        for item in values:
            require(isinstance(item, dict) and item.keys() == {"id", "name", *fields})
            key = item["id"]
            require(isinstance(key, str) and 0 < len(key) <= 64 and key not in seen)
            seen.add(key)
            name = item["name"]
            require(isinstance(name, str) and name.strip() and len(name) <= 150)
            yield item

    for board in items(boards, ("color", "columns"), 100):
        require(board["color"] in ("teal", "blue", "rose", "gold", "neutral"))
        for column in items(board["columns"], ("tasks",), 50):
            for task in items(column["tasks"], ("description", "priority", "due", "people"), 1000):
                require(isinstance(task["description"], str) and len(task["description"]) <= 10000)
                require(task["priority"] in ("Low", "Medium", "High"))
                people = task["people"]
                require(isinstance(people, list) and len(people) <= 100)
                require(all(isinstance(person, str) and person.startswith("person.")
                            and len(person) <= 255 for person in people))
                due = task["due"]
                require(isinstance(due, str) and (not due or date.fromisoformat(due).isoformat() == due))