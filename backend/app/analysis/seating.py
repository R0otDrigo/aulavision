from app.core.room25d import Person, Room25D


def auto_seat(room: Room25D) -> Room25D:
    """Sienta un alumno en cada silla con seat_slot que esté libre."""
    taken = {p.seat_id for p in room.people}
    ids = {p.id for p in room.people} | {o.id for o in room.objects}
    new = []
    for chair in room.objects:
        if chair.type != "chair" or chair.seat_slot is None or chair.id in taken:
            continue
        pid, n = f"st_{chair.id}", 1
        while pid in ids:
            n += 1
            pid = f"st_{chair.id}_{n}"
        ids.add(pid)
        new.append(Person(id=pid, position=chair.seat_slot.position, seat_id=chair.id))
    return room.model_copy(update={"people": [*room.people, *new]})
