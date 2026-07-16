"""Reconnect supervision for a Mercury BLE client."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from bleak.backends.device import BLEDevice

from .client import MercuryClient

_LOGGER = logging.getLogger(__name__)


class MercuryManager:
    """Maintain a connection and expose stable callbacks to HA entities."""

    def __init__(self, device_provider: Callable[[], BLEDevice | None], name: str) -> None:
        self._device_provider = device_provider
        self.name = name
        self.client: MercuryClient | None = None
        self._listeners: set[Callable[[], None]] = set()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._remove_client_listener: Callable[[], None] | None = None

    @property
    def connected(self) -> bool:
        return bool(self.client and self.client.connected)

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def _notify(self) -> None:
        for listener in tuple(self._listeners):
            listener()

    async def start(self) -> None:
        self._stop.clear()
        self._task = asyncio.create_task(self._run(), name=f"Mercury {self.name}")

    async def stop(self) -> None:
        self._stop.set()
        if self.client:
            await self.client.disconnect()
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    async def _run(self) -> None:
        delay = 2
        while not self._stop.is_set():
            device = self._device_provider()
            if device is None:
                await self._wait(5)
                continue
            client = MercuryClient(device, self.name)
            self.client = client
            self._remove_client_listener = client.add_listener(self._notify)
            try:
                await client.connect()
                delay = 2
                await client._disconnect_event.wait()  # Connection lifecycle signal.
            except asyncio.CancelledError:
                raise
            except Exception:  # BLE failures are expected and retried with backoff.
                _LOGGER.debug("Mercury BLE connection failed", exc_info=True)
            finally:
                if self._remove_client_listener:
                    self._remove_client_listener()
                    self._remove_client_listener = None
                await client.disconnect()
                self._notify()
            await self._wait(delay)
            delay = min(delay * 2, 60)

    async def _wait(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stop.wait(), seconds)
        except TimeoutError:
            pass
