AXIS_WRAP_THRESHOLD = 1.5


def axis_motion_direction(previous, current, initial_direction=-1):
    """Return 0/1 for decreasing/increasing motion on a wrapping joystick axis."""
    if previous is None:
        return initial_direction

    delta = current - previous
    if abs(delta) >= AXIS_WRAP_THRESHOLD:
        # Rotary encoders commonly expose a cyclic -1.0..1.0 axis.  Crossing
        # either end is still motion in the same direction, not a reversal.
        delta = -delta

    if delta > 0:
        return 1
    if delta < 0:
        return 0
    return -1
