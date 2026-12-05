"""A settings card value as saved and as picked since: the pending check, Confirm and Discard in one place."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass
class PendingValue(Generic[T]):
    """The saved value (`original`) and the value picked since (`pending`).

    Dicts and lists are copied on every hand-over, so editing the pending value in place
    never changes the saved one.
    """

    original: T
    pending: T

    @classmethod
    def of(cls, value: T) -> PendingValue[T]:
        """A value saved as `value`, with nothing picked since."""
        return cls(deepcopy(value), deepcopy(value))

    def is_changed(self) -> bool:
        return self.pending != self.original

    def load(self, value: T) -> None:
        """The saved value was read again: it is both saved and picked."""
        self.original = deepcopy(value)
        self.pending = deepcopy(value)

    def commit(self) -> None:
        """The pending value was written: it is the saved value now."""
        self.original = deepcopy(self.pending)

    def revert(self) -> None:
        """Discard: the pending value goes back to the saved one."""
        self.pending = deepcopy(self.original)
