"""Offline placeholders for the store adapter operations."""


class StoreOperationUnavailable(Exception):
    """An operation has no live implementation in this release."""


class StoreStub:
    """Represent a store while discovery and claiming are under development."""

    def __init__(self, name: str) -> None:
        self.name = name

    def scan(self) -> None:
        """Reserve the entry point for promotion discovery."""
        raise StoreOperationUnavailable(f"{self.name}: promotion discovery is a stub.")

    def claim(self) -> None:
        """Reserve the entry point for adding an eligible offer to a library."""
        raise StoreOperationUnavailable(f"{self.name}: game claiming is a stub.")
