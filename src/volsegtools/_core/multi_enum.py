"""
We have to support Python 3.12 due to the VRML. In that version there is no
official class for multi-value enums. So we have to roll our own, simple
version.
"""

from typing import override

import enum


class MultiValueStrEnum(enum.StrEnum):
    """Represents multiple string values via a single label."""

    _aliases: tuple[str, ...]

    def __new__(cls, value, *aliases):
        self = str.__new__(cls, value)
        self._value_ = value
        self._aliases = aliases
        return self

    @classmethod
    @override
    def _missing_(cls, value):
        for member in cls:
            if value in member._aliases:
                return member
        return None

    @property
    def values(self) -> tuple[str, ...]:
        """Return collection of aliases for given value."""
        return (self.value, *self._aliases)
