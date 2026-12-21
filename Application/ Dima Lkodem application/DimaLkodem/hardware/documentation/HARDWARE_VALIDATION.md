# Hardware validation checklist

No pin assignment is given here on purpose: it must come from the real board schematic and be verified on the prototype.
Mark each item PASS / FAIL with date and who tested. Everything is currently **NOT PERFORMED**.

| # | Check | Status |
|---|---|---|
| 1 | Exact MCU board/module, flash size, PSRAM present and usable | NOT PERFORMED |
| 2 | Display controller IC and its max SPI clock; colour mode | NOT PERFORMED |
| 3 | SD slot wiring (shared with display SPI or separate); read throughput | NOT PERFORMED |
| 4 | I2S audio: 16 kHz mono WAV playback from SD without dropouts while screen updates | NOT PERFORMED |
| 5 | Speaker impedance; amplifier supply voltage; volume without MCU brown-out | NOT PERFORMED |
| 6 | Six buttons: GPIO choice, debounce, no conflict with boot/flash pins | NOT PERFORMED |
| 7 | Native USB enumerates as CDC; portal detects device and completes HELLO | NOT PERFORMED |
| 8 | Full package transfer and verified commit over USB; pull-out during transfer keeps old content | NOT PERFORMED |
| 9 | Power: battery protection, regulator, charging while in use, runtime on 5000 mAh | NOT PERFORMED |
| 10 | Clock source (RTC module vs time set at sync) and survival over power loss | NOT PERFORMED |
| 11 | Arabic text rendering spike (shaping, RTL, mixed with French digits) | NOT PERFORMED |
