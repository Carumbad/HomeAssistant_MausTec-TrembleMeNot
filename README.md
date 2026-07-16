<p align="center">
  <img src="images/logo.png" width="360" alt="Maus-Tec Electronics">
</p>

# Maus-Tec TrembleMeNot for Home Assistant

[![HACS validation](https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot/actions/workflows/validate.yml/badge.svg)](https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot/actions/workflows/validate.yml)
[![Hassfest](https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot/actions/workflows/hassfest.yml/badge.svg)](https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot/actions/workflows/hassfest.yml)
[![GitHub release](https://img.shields.io/github/v/release/Carumbad/HomeAssistant_MausTec-TrembleMeNot)](https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A native Home Assistant custom integration for the Maus-Tec TrembleMeNot,
including compatible Tremblr BT hardware. It communicates locally over Bluetooth LE
and works through Home Assistant's local adapters or stock ESPHome Bluetooth proxies.

## Features

- Automatic Bluetooth discovery and UI setup
- Persistent connection with reconnect backoff
- Motor speed control using the official app's response curve
- Separate soft-stop and emergency-stop controls
- Safe 150 ms Air In / Air Out pulses and explicit valve close
- Running, fault, stop-requested, and pressure-hold states
- Speed and pressure telemetry
- TS-Code capability discovery for firmware variation

## Install with HACS

1. Open HACS in Home Assistant.
2. Open the menu and choose **Custom repositories**.
3. Add `https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot` as an **Integration**.
4. Install **Maus-Tec TrembleMeNot** and restart Home Assistant.
5. Power on the controller and open **Settings → Devices & services**. Confirm the
   discovered controller or select **Add integration → Maus-Tec TrembleMeNot**.

## Manual installation

Copy `custom_components/maustec_tremblemenot` into the same path under your Home Assistant
configuration directory, restart Home Assistant, then add **Maus-Tec TrembleMeNot** from
Settings → Devices & services.

### Upgrading from 0.1.x

Version 0.2.0 changes the integration domain from `maustec_mercury` to
`maustec_tremblemenot`. Home Assistant cannot migrate config entries between domains.
Remove the old orphaned entry, restart Home Assistant, and add **Maus-Tec TrembleMeNot**
again. Existing automations may need their entity IDs updated.

Keep the official controller or remote available during initial testing. Test with the
machine unloaded before using any automation.

## ESPHome Bluetooth proxy

No custom ESPHome component is needed. A standard proxy near the controller is enough:

```yaml
esp32_ble_tracker:

bluetooth_proxy:
  active: true
  cache_services: true
  connection_slots: 3
```

The controller occupies one active slot while connected. Home Assistant automatically
chooses between local adapters and compatible proxies.

## Safety behavior

- **Soft stop** sends `S1`.
- **Emergency stop** sends `S0`.
- **Air in/out** opens the requested valve for 150 ms and then sends `S12` to close it.
- A speed setting of zero sends a zero-speed motor command.

Avoid automations that can start the motor unexpectedly. Home Assistant and Bluetooth
must not be treated as the only emergency-stop mechanism.

## Protocol

Control uses newline-terminated TS-Code on the Mercury UART GATT service. Commands carry
a rolling `Q0..Q999` nonce and are accepted only after a matching `OK` acknowledgement.
The integration decodes the controller's 100-byte Mercury Readings notification packet
and rate-limits Home Assistant state publication to four updates per second.

## Supported firmware

The implementation is based on the reverse-engineered Maus-Tec TrembleMeNot protocol and
supports capability discovery at runtime. It is intended for Mercury controller boards
used in Tremblr BT, Tremble-Me-Not, and Mercury 1000-class devices. Available entities
depend on the capabilities reported by the installed firmware.

## Contributing

Bug reports and protocol observations are welcome in the
[issue tracker](https://github.com/Carumbad/HomeAssistant_MausTec-TrembleMeNot/issues). Include the Home
Assistant version, controller name, firmware capstring, and relevant debug logs. Do not
include Bluetooth addresses or other private identifiers unless necessary.

## License and trademarks

The integration source is released under the [MIT License](LICENSE). Maus-Tec,
Tremble-Me-Not, Tremblr, and Mercury product names and marks belong to their respective
owners. This community integration is not represented as an official Maus-Tec release.
