"""Persistent SDL model identities and controller selection policy."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Controller:
    index: int
    instance_id: int
    guid: str
    name: str

    @property
    def profile_id(self):
        # SDL GUID identifies the model/driver, not the individual unit.
        return (self.guid.casefold(), self.name)


def automatic_selection(devices, profiles, selected, preferred=None, *, dp_slots=None):
    """Return (mode name, slots) or None when no registered device is present."""
    by_id = {device.instance_id: device for device in devices}
    order = [preferred, *selected, *by_id]
    for instance in order:
        device = by_id.get(instance)
        if device is None or not (mode := profiles.get(device.profile_id)):
            continue
        if mode != "iidx_dp":
            return mode, (instance, None)

        # Retain the sides of surviving registered pads. Fill gaps with other
        # registered pads before using any unregistered fallback, even if that
        # fallback is already occupying a slot.
        registered = {
            candidate_id for candidate_id, candidate in by_id.items()
            if profiles.get(candidate.profile_id) == mode
        }
        remembered = dp_slots if dp_slots is not None else selected
        slots = [candidate if candidate in registered else None for candidate in remembered]
        candidates = [instance, *by_id]
        for eligible in (registered, {
            candidate_id for candidate_id, candidate in by_id.items()
            if candidate.profile_id not in profiles
        }):
            for index, current in enumerate(slots):
                if current is None:
                    slots[index] = next(
                        (candidate for candidate in [remembered[index], *candidates]
                         if candidate in eligible and candidate not in slots),
                        None,
                    )
        return mode, tuple(slots)
    return None
