"""Deterministic, label-aware layouts for document neighborhoods."""
import math


def readable_elements(elements, focus, compact=False):
    nodes = [item for item in elements if 'source' not in item['data']]
    if not nodes:
        return elements
    columns = 3 if compact else max(3, math.ceil(math.sqrt(len(nodes) * .75)))
    rows = math.ceil(len(nodes) / columns)
    slots = [(column * 152, row * 92) for row in range(rows) for column in range(columns)]
    center = ((columns - 1) * 76, (rows - 1) * 46)
    focus_slot = min(slots, key=lambda point: (point[0] - center[0]) ** 2 + (point[1] - center[1]) ** 2)
    slots.remove(focus_slot)
    others = sorted((item for item in nodes if item['data']['id'] != focus),
                    key=lambda item: (item['data']['kind'], item['data']['id']))
    for item in nodes:
        item['data']['size'] = 42 if item['data']['id'] == focus else min(36, item['data']['size'])
    for item, (x, y) in zip(others, slots):
        item['position'] = {'x': x, 'y': y}
    for item in nodes:
        if item['data']['id'] == focus:
            item['position'] = {'x': focus_slot[0], 'y': focus_slot[1]}
    return elements
