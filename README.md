# USB/IP Windows Manager (WinUI)

A modern, high-performance GUI wrapper for the `usbip-win` command-line tools. Designed to bridge USB devices from remote servers (like OpenWrt or Linux gateways) to Windows 11 with ease.

## ✨ Features
* **WinUI 3 / Windows 11 Theme**: Natively styled using the Sun Valley (`sv_ttk`) dark theme.
* **Persistent History**: Remembers your recently connected Server IPs with an autocomplete dropdown.
* **Freeze-Proof Engine**: Uses physical temp-file piping to prevent UI deadlocks during driver handshake.
* **Integrated Driver Setup**: Click-to-install the Virtual Host Controller directly from the UI.
* **Self-Elevating**: Automatically requests Administrator privileges required for driver interaction.

## 🚀 Setup & Requirements

### System Compatibility
* **Verified Engine**: `usbip-win 0.3.6-dev`
* **OS**: Windows 10/11 (64-bit)
* **Status**: Driver must be installed (via the GUI button or `usbip.exe install`).

### Usage
1. Run `usbip-gui.exe`.
2. If the button says **"Install Driver"**, click it first to register the VHCI hub (Requires Admin).
3. Enter the **Server IP** of your remote host.
4. Click **Scan Devices**.
5. Select your device and click **Attach Selected**.

## 🛠 Developer Information

### Build from Source
To recompile the portable executable:
1. Ensure Python 3.10+ is installed.
2. `pip install pyinstaller sv_ttk`
3. Run `build.bat`.

## 📁 File Manifest
* `usbip-gui.exe`: The main application.
* `usbip.exe`: The underlying engine (v0.3.6-dev).
* `usb.ids`: Database for hardware vendor/product identification.
* `usbip_vhci.* / usbip_stub.*`: Windows kernel driver files.
* `usbip_history.json`: Local history storage.

---
**Maintained by Seiko Santana**