"""Map native Element encoder destinations to observed Resolve values and OLED cells."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ValueTarget:
    row: int
    column: int
    fields: tuple[str, ...]


def rgb_fields(prefix):
    return tuple(f"{prefix}_{channel}" for channel in "rgb")


OFFSET_FIELDS = rgb_fields("offset")
KB_FIELDS = {
    "primary": (
        ("lift_y",), ("gamma_y",), ("gain_y",),
        ("contrast",), ("pivot",), ("luma_mix",),
        ("saturation",), ("hue",), OFFSET_FIELDS,
        ("offset_r",), ("offset_g",), ("offset_b",),
    ),
    "primary adj": (
        ("highlights",), ("color_boost",), ("temperature",),
        ("shadows",), ("mid_detail",), ("tint",),
    ),
    "log": (
        ("offset_r",), ("offset_g",), ("offset_b",),
        OFFSET_FIELDS, (), (),
        ("contrast",), ("pivot",), (),
        ("saturation",), ("hue",), (),
    ),
}
PRIMARY_TK_WHEELS = ("lift", "gamma", "gain")
TK_WHEELS = {
    "primary": PRIMARY_TK_WHEELS,
    "primary adj": PRIMARY_TK_WHEELS,
}


def value_target(panel, bank, physical_index, native_index=None):
    """Use the physical axis for placement and the forwarded axis for the value."""
    bank = bank.strip().casefold()
    if bank == "grade":
        if panel == "kb" and native_index is None:
            return None  # Grade's Kb layout reorders the native Primary encoders.
        bank = "primary"
    if native_index is None:
        native_index = physical_index

    if panel == "kb" and 0 <= physical_index < 12:
        fields = KB_FIELDS.get(bank, ())
        if 0 <= native_index < len(fields) and fields[native_index]:
            return ValueTarget(1 + physical_index // 3, physical_index % 3, fields[native_index])
    if panel == "tk" and bank in TK_WHEELS and 0 <= physical_index < 9 and 0 <= native_index < 9:
        wheel = TK_WHEELS[bank][native_index // 3]
        fields = (f"{wheel}_y",) if native_index % 3 == 2 else rgb_fields(wheel)
        return ValueTarget(1, physical_index // 3, fields)
    if panel == "mf" and bank in KB_FIELDS and physical_index == 2:
        return ValueTarget(4, 0, OFFSET_FIELDS)
    return None
