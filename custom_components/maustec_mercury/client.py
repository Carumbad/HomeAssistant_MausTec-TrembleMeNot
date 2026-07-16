"""BLE client and connection lifecycle for Maus-Tec TrembleMeNot controllers."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

from bleak.backends.device import BLEDevice
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from .const import TELEMETRY_UUID, TSCODE_RX_UUID, TSCODE_TX_UUID
from .protocol import (
    ACK_RE,
    DeviceCapabilities,
    Telemetry,
    parse_capstring,
    parse_telemetry,
    speed_command,
)

_LOGGER = logging.getLogger(__name__)


class MercuryConnectionError(Exception):
    """Raised when the TrembleMeNot controller cannot be reached."""


class MercuryCommandError(Exception):
    """Raised when a command fails or is rejected."""


class MercuryClient:
    """Connected Mercury BLE protocol client."""

    def __init__(self, device: BLEDevice, name: str) -> None:
        self.device = device
        self.name = name
        self.capabilities = DeviceCapabilities()
        self.telemetry: Telemetry | None = None
        self.connected = False
        self._client: BleakClientWithServiceCache | None = None
        self._nonce = 0
        self._pending: dict[int, asyncio.Future[str]] = {}
        self._cap_lines: list[str] | None = None
        self._cap_event = asyncio.Event()
        self._listeners: set[Callable[[], None]] = set()
        self._disconnect_event = asyncio.Event()
        self._command_lock = asyncio.Lock()
        self._last_telemetry_notify = 0.0
        self._keepalive_task: asyncio.Task[None] | None = None

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def _notify_listeners(self) -> None:
        for listener in tuple(self._listeners):
            listener()

    async def connect(self) -> None:
        """Connect via the best Home Assistant Bluetooth adapter/proxy."""
        self._disconnect_event.clear()
        self._client = await establish_connection(
            BleakClientWithServiceCache,
            self.device,
            self.name,
            self._on_disconnect,
            max_attempts=3,
        )
        await self._client.start_notify(TSCODE_RX_UUID, self._on_tscode_rx)
        await self._client.start_notify(TELEMETRY_UUID, self._on_telemetry)
        self.connected = True
        self._notify_listeners()
        await self.discover_capabilities()
        self._keepalive_task = asyncio.create_task(
            self._keepalive_loop(), name=f"Mercury keepalive {self.name}"
        )

    async def disconnect(self) -> None:
        """Safely close the GATT connection."""
        client, self._client = self._client, None
        self.connected = False
        if self._keepalive_task:
            self._keepalive_task.cancel()
            self._keepalive_task = None
        self._fail_pending(MercuryConnectionError("Disconnected"))
        if client and client.is_connected:
            await client.disconnect()
        self._notify_listeners()

    def _on_disconnect(self, _client: BleakClientWithServiceCache) -> None:
        self.connected = False
        self._client = None
        self._fail_pending(MercuryConnectionError("Bluetooth link lost"))
        self._disconnect_event.set()
        self._notify_listeners()

    def _fail_pending(self, error: Exception) -> None:
        for future in self._pending.values():
            if not future.done():
                future.set_exception(error)
        self._pending.clear()

    def _on_tscode_rx(self, _sender: object, data: bytearray) -> None:
        text = bytes(data).decode("ascii", errors="ignore").strip("\x00\r\n ")
        for line in filter(None, (part.strip() for part in text.splitlines())):
            match = ACK_RE.match(line)
            if match:
                nonce = int(match["nonce"])
                if future := self._pending.pop(nonce, None):
                    if not future.done():
                        future.set_result(match["status"])
            elif self._cap_lines is not None:
                self._cap_lines.append(line)
                self._cap_event.set()

    def _on_telemetry(self, _sender: object, data: bytearray) -> None:
        if telemetry := parse_telemetry(bytes(data)):
            self.telemetry = telemetry
            now = time.monotonic()
            if now - self._last_telemetry_notify >= 0.25:
                self._last_telemetry_notify = now
                self._notify_listeners()

    async def discover_capabilities(self) -> DeviceCapabilities:
        """Request and collect the multiline TS-Code capstring."""
        self._require_client()
        self._cap_lines = []
        self._cap_event.clear()
        await self._client.write_gatt_char(TSCODE_TX_UUID, b"S115\n", response=True)
        deadline = asyncio.get_running_loop().time() + 2.0
        while asyncio.get_running_loop().time() < deadline:
            try:
                await asyncio.wait_for(self._cap_event.wait(), 0.3)
                self._cap_event.clear()
            except TimeoutError:
                break
        lines, self._cap_lines = self._cap_lines, None
        self.capabilities = parse_capstring(lines or [])
        self._notify_listeners()
        return self.capabilities

    async def command(
        self,
        command: str,
        *,
        timeout: float = 1.2,
        accepted_statuses: tuple[str, ...] = ("OK",),
    ) -> str:
        """Send one nonce-correlated TS-Code command."""
        async with self._command_lock:
            client = self._require_client()
            nonce = self._nonce
            self._nonce = (nonce + 1) % 1000
            future = asyncio.get_running_loop().create_future()
            self._pending[nonce] = future
            payload = f"{command} Q{nonce}\n".encode("ascii")
            try:
                await client.write_gatt_char(TSCODE_TX_UUID, payload, response=True)
                status = await asyncio.wait_for(future, timeout)
            except TimeoutError as error:
                self._pending.pop(nonce, None)
                raise MercuryCommandError(f"No acknowledgement for {command}") from error
            if status not in accepted_statuses:
                raise MercuryCommandError(f"{command} returned {status}")
            return status

    async def _keepalive_loop(self) -> None:
        """Detect a hung proxy/radio and let the manager reconnect it."""
        misses = 0
        try:
            while self.connected:
                await asyncio.sleep(10)
                try:
                    await self.command("S113", accepted_statuses=("OK", "NO_CAPABILITY"))
                    misses = 0
                except (MercuryCommandError, MercuryConnectionError):
                    misses += 1
                    if misses >= 3:
                        _LOGGER.debug("Mercury keepalive failed three times; reconnecting")
                        if self._client:
                            await self._client.disconnect()
                        return
        except asyncio.CancelledError:
            return

    def _require_client(self) -> BleakClientWithServiceCache:
        if not self._client or not self.connected:
            raise MercuryConnectionError("Controller is not connected")
        return self._client

    async def set_speed_percent(self, percent: float) -> None:
        """Set motor speed using the official app's square mapping curve."""
        motor = self.capabilities.motor
        raw = round((max(0.0, min(100.0, percent)) / 100.0) ** 2 * motor.maximum)
        await self.command(speed_command(motor.channel, raw))

    async def soft_stop(self) -> None:
        await self.command("S1")

    async def emergency_stop(self) -> None:
        await self.command("S0")

    async def air_in(self) -> None:
        await self.command("S11")

    async def air_out(self) -> None:
        await self.command("S10")

    async def air_close(self) -> None:
        await self.command("S12")
