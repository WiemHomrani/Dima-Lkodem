# Dima Lkodem (ديما القدام)

Offline educational ecosystem: **Teacher Portal** (Windows desktop, this repo) + **Educational Box** (ESP32-WROOM, firmware maintained in the separate Arduino sketch).

## Status

| Area | State |
|---|---|
| Teacher Portal (students, modules, exercises, results, dashboard, sync page, settings) | Implemented, software-tested headless |
| FR / EN / AR with RTL, persistent language | Implemented, tested headless (visually checked on Linux offscreen only) |
| Shared JSON schemas, package builder + validator, result import | Implemented, software-tested |
| USB protocol v1 + portal client | Implemented; export builds the selected package and transfers it over serial, tested **only against a simulated box** |
| Box firmware (ESP32-WROOM) | Implemented in the separate Arduino sketch; the complete USB/results workflow still needs physical-device testing |
| Windows `.exe` | PyInstaller build verified on Windows; executable not hardware-tested |
| Any real hardware, USB, audio, display, battery | **NOT TESTED** |

## Run from source
```
pip install -r requirements-dev.txt
python run_portal.py
python -m pytest teacher_portal/tests -q
```
The Synchronization page scans available serial ports at startup and periodically, and includes a **Refresh ports** button. Select a student, choose exercises to export, and the portal transfers the package and assigns that student to the box. Port detection is shown separately from a successful firmware HELLO / HELLO_OK handshake. The complete workflow has not yet been validated on physical hardware.
Data lives in `%APPDATA%\DimaLkodem` (Windows) or `~/.dima_lkodem`; override with `DIMA_DATA_DIR`.

## Build the Windows .exe
- **Locally:** install Python 3.10+ on Windows, double-click `build_exe.bat` -> `dist\DimaLkodem\DimaLkodem.exe`
  (the script runs the tests first). Ship the whole `dist\DimaLkodem` folder.
- **GitHub:** push the repo, run the *Build Teacher Portal (.exe)* workflow (Actions tab), download the artifact.

## Send exercises and collect results
1. In **Synchronization**, select the student who will use the box.
2. Choose the modules/exercises and export. The portal sends the package over USB and assigns the selected student.
3. After the student completes exercises, reconnect the box and choose **Fetch results (USB)**.
4. Open **Results** and filter by the student. The portal imports results into its local database and acknowledges them to the box.

If USB is unavailable, the generated package remains in `%APPDATA%\DimaLkodem\outgoing_packages` for a later retry. The normal workflow does not require an SD card.

## Layout
`teacher_portal/` app and tests, `shared/` schemas + protocol spec, `educational_box/simulator/` host-side box simulation,
`hardware/` validation checklist (no pin map until validated), `docs/` architecture and box UI draft.
`shared/examples/results.example.jsonl` is a format example with placeholder IDs, not real data.
