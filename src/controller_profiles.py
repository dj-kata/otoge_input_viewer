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


def automatic_selection(devices, profiles, selected, preferred=None):
    """Return (mode name, slots) or None when no registered device is present."""
    by_id = {device.instance_id: device for device in devices}
    order = [preferred, *selected, *by_id]
    for instance in order:
        device = by_id.get(instance)
        if device is None or not (mode := profiles.get(device.profile_id)):
            continue
        secondary = None
        if mode == "iidx_dp":
            for candidate_id in [*selected, *by_id]:
                candidate = by_id.get(candidate_id)
                if candidate is not None and candidate_id != instance:
                    if profiles.get(candidate.profile_id) in (None, mode):
                        secondary = candidate_id
                        break
        # Don't swap DP sides simply because the other DP controller reconnected.
        if mode == "iidx_dp" and (instance == selected[1] or (secondary is not None and secondary == selected[0])):
            return mode, (secondary, instance)
        return mode, (instance, secondary)
    return None
