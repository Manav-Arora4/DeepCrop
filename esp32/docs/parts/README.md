# DeepCrop sensor node: parts reference

One entry for each part the project actually uses (bought 2026-10-30), with its pinout, the limits that matter and the source documents. Official datasheets are in `datasheets/`. The Crowtail pH board's schematic and sample code are in `crowtail_ph/`.

Wiring summary (firmware pins are in `../../firmware/tomato_node/tomato_node.ino`):

| From | To | Wire |
|---|---|---|
| ESP32 **3V3** | breadboard red + rail | M-F |
| ESP32 **G** | breadboard blue − rail | M-F |
| DHT22 `+` / `−` | + rail / − rail | M-F |
| DHT22 `OUT` | ESP32 **GPIO 4** | F-F |
| Moisture board VCC / GND | + rail / − rail | M-F |
| Moisture board **AO** | ESP32 **GPIO 1** | F-F |
| pH board **VCC** | ESP32 **5V** | M-F, male end pushed into the Crowtail plug |
| pH board **GND** | − rail | M-M |
| pH board **SIG** | ESP32 **GPIO 2**, direct, no divider | M-F |

**Wire colour scheme used on the build** (colours have no electrical effect; they only make the wiring readable):

| Colour | Meaning | Used for |
|---|---|---|
| Red | 3.3 V power | ESP32 3V3 → + rail; DHT22 `+` → + rail |
| Grey | 3.3 V power (exception) | Moisture VCC → + rail. The red jumper wouldn't grip this module's VCC pin |
| Black (brown if black runs out) | Ground | ESP32 G → − rail; every sensor GND → − rail |
| Orange | 5 V power | pH board VCC → ESP32 5V |
| Yellow | Signal | Moisture AO → GPIO 1 |
| Green | Signal | DHT22 OUT → GPIO 4 |
| Blue | Signal | pH SIG → GPIO 2 |

---

## 1. ESP32-S3 DevKit (ESP32-S3-WROOM-1 N16R8): Robu SKU R263505

**This is a clone, not the Espressif DevKitC-1.** Its header order differs, so always use the pin labels printed on the board.

- **Module:** ESP32-S3-WROOM-1, N16R8 = 16 MB quad flash + 8 MB **octal** PSRAM. See `datasheets/esp32-s3-wroom-1_datasheet.pdf` and `datasheets/esp32-s3_chip_datasheet.pdf`.
- **USB ports (bottom edge):**
  - **UART** (right): goes through the on-board **CH340** USB-serial chip (`datasheets/ch340_usb_serial_datasheet.pdf`). It shows up on this PC as **COM3**. Use it for flashing and the serial monitor.
  - **PROG** (left): the S3's native USB.
- **Power quirk:** the USB-C sockets have no CC resistors, so the board gets **no power from a USB-C to USB-C cable**. Use a **USB-A to USB-C** cable.
- **Never** power it while it's on the pink conductive shipping foam, because that foam shorts the pins together.
- **LEDs:** red ON LED, a TX/RX LED pair and an RGB LED. The factory demo cycles the RGB LED.
- **Buttons:** BOOT (GPIO 0) and RESET. arduino-cli auto-resets into the bootloader, so neither normally needs pressing.

**Header pins as printed on the board** (USB at the bottom, read top to bottom; checked against the user's photo):

| Left header | Right header |
|---|---|
| 3V3 | G |
| 3V3 | TX (GPIO 43) |
| RST (do not wire) | RX (GPIO 44) |
| **4** ← DHT22 | **1** ← moisture AO |
| 5 | **2** ← pH SIG |
| 6 | 42 |
| 7 | 41 |
| 15 | 40 |
| 16 | 39 |
| 17 | 38 |
| 18 | 37 (PSRAM, do not use) |
| 8 | 36 (PSRAM, do not use) |
| 3 (strapping) | 35 (PSRAM, do not use) |
| 46 (strapping) | 0 (BOOT button) |
| 9 | 45 (strapping) |
| 10 | 48 |
| 11 | 47 |
| 12 | 21 |
| 13 | 20 (USB D+) |
| 14 | 19 (USB D−) |
| **5V** ← pH VCC | G |
| G | G |

The middle rows were read from a photo. If a label on the board disagrees with this table, trust the board.

**Electrical rules:**
- GPIO voltage is **3.3 V max**. Never put 5 V on a GPIO.
- Analog inputs must be **ADC1 = GPIO 1–10**. ADC2 can't be read while Wi-Fi is on.
- With 11 dB attenuation the ADC reads 0 to about 3.1 V accurately. The firmware uses `analogReadMilliVolts()`, which applies the chip's factory calibration.
- Don't use the strapping pins 0, 3, 45 or 46, the USB pins 19 and 20, or the PSRAM pins 35–37.
- 3V3 pin current budget: about 500 mA from the on-board regulator, which is plenty for these sensors.

## 2. DHT22 / AM2302 temperature and humidity module: Robu SKU 30772

- **Datasheet:** `datasheets/dht22_am2302_datasheet.pdf`
- **Module pins:** `+` (VCC), `OUT` (data), `−` (GND). The order varies between module makers, so read the labels.
- **Supply:** 3.3–6 V. This project powers it from 3V3.
- **Pull-up:** the 3-pin module has a pull-up resistor on board, so none needs adding. A bare 4-pin DHT22 would need 4.7–10 kΩ from DATA to VCC.
- **Range and accuracy:** −40 to 80 °C ±0.5 °C, 0–100 % RH ±2–5 % RH.
- **Timing:** read it **no more than once every 2 s**. The firmware reads it once a minute.
- **Placement:** keep it in open air, outside any enclosure and away from the ESP32. The module warms up slightly when powered.
- The firmware sends `null` for a failed read and never makes up a value.

## 3. Soil moisture hygrometer (resistive fork + LM393 board): Robu SKU 12251

- **Datasheet for the comparator chip:** `datasheets/lm393_comparator_datasheet.pdf`. The module itself is generic (FC-28 / YL-69 style) and has no official datasheet.
- **Parts:**
  - The fork probe, joined by a 2-wire lead to the 2 pins on the narrow end of the small board. The lead's polarity doesn't matter.
  - The small board, whose 4 pins are **VCC, GND, DO, AO**.
- **AO** is an analog voltage: **higher when dry, lower when wet**. It goes to GPIO 1.
- **DO** is an on/off threshold output set by the blue knob. It's not used here.
- **Supply:** 3.3–5 V. This project powers it from 3V3, so AO can't exceed 3.3 V.
- **Two LEDs:** power, and DO-active.
- **Calibration:** set `CALIBRATION_MODE true` and read AO with the probe in dry air (`MOISTURE_DRY_MV`), then in water up to the line (`MOISTURE_WET_MV`).
- **Limitation:** DC current through the fork corrodes it, so readings drift and depend on soil salinity. Record this as a data-quality limitation. Only the fork goes in soil or water; keep the small board dry.

## 4. ELECROW Crowtail pH sensor (board + BNC probe): Robu SKU 1855118, Elecrow CRT14016P

- **Sources:**
  - [Elecrow wiki](https://www.elecrow.com/wiki/crowtail--ph-sensor.html)
  - [Product page](https://www.elecrow.com/crowtail-ph-sensor.html)
  - Eagle schematic and board files: `crowtail_ph/crowtail-PH Sensor v1.0.sch` / `.brd`
  - Elecrow sample code: `crowtail_ph/elecrow_sample_code.ino`
- **Box contents:** red board with BNC socket, BNC glass probe, and a 4-pin Crowtail-to-Crowtail cable.
- **Connector pins** (as printed on the board, top to bottom): **GND, VCC, NC, SIG**. The cable's white plug doesn't fit jumper sockets, so push male jumper pins into the holes of the cable's far plug and tape them in place. The usual Crowtail colours are black GND, red VCC, white NC and yellow SIG, but check them against the board labels.
- **Supply:** **5 V** per Elecrow's spec. Use ESP32 **5V**.
- **What the circuit does,** from the schematic:
  - XC6206 LDO: VCC → **3.3 V**, which powers the OPA333 op-amp.
  - A second XC6206: VCC → **1.8 V**, which biases the probe's reference electrode.
  - OPA333 unity-gain buffer: probe → **51 kΩ series resistor** → SIG.
  - So **SIG can never exceed 3.3 V. It's safe to wire straight to GPIO 2, and a divider is not needed.** An external divider would actually distort the reading, because it forms a second divider with the 51 kΩ resistor.
- **Signal:**
  - About **1766 mV at pH 7**, per Elecrow's sample code: raw 365 of 1023 at a 4.95 V reference.
  - It changes about **59 mV per pH unit** at 25 °C, with **higher mV = more acidic**.
  - So the usable range is roughly 1.35–2.2 V. `config.h` uses `PH7_MV 1766` / `PH4_MV 1943` as nominal, uncalibrated constants.
- **Specs:** pH 0–14, 0–60 °C, response time under 2 min.
- **Calibration:** none (the project has no buffer solutions). Readings are **relative only**. Always log the raw mV, and never present the value as absolute soil pH.

**Probe care** (from the Chinese leaflet that came with the probe, translated):
1. Before first use, or after long storage, soak the glass bulb and ceramic junction in 3 mol/L KCl for 8 h to activate it. Without KCl, soak it in the liquid from its storage cap.
2. Keep the BNC plug clean and dry.
3. The internal reference solution is 3 mol/L KCl.
4. Rinse the probe between solutions so they don't contaminate each other.
5. A dirty bulb or junction gives a lower slope and a slower response; clean it to recover.
6. Don't leave it soaking in acidic fluoride solutions.
7. While measuring, slide the rubber sleeve off the ceramic junction and the fill hole so the salt bridge can flow.
8. Store it with the cap of storage solution on. **Never let the bulb dry out, and never store it in plain or distilled water.**

**Measuring soil:**
- **Don't push the probe into soil.** The glass bulb scratches or breaks, and dry soil gives meaningless readings.
- Mix soil with distilled water, about 1 : 2 by weight (e.g. 20 g soil + 40 ml water).
- Stir, let it settle for 10–15 min, then dip the probe into the liquid.

## 5. MB102 830-point breadboard: Robu SKU 24438

- **Power rails:** two pairs, one along each long edge, marked red `+` and blue `−`. On some MB102 boards each rail is **split in the middle**, which shows as a gap in the printed red/blue line. If yours is split, keep all the rail connections on one half, or bridge the gap with a short jumper.
- **Terminal strips:** under each column number, holes **a–e** are connected to each other, and so are holes **f–j**. The centre gap separates the two halves, and neighbouring numbers are not connected.
- The ESP32-S3 DevKit is too wide for this board, so it stays off the breadboard and is wired with jumpers. The breadboard is only used as a 3V3/GND distribution strip.

## 6. Jumper wires: Robu SKUs 7450 (M-F 20 cm), 31294 (M-M 30 cm), 44299 (F-F 10 cm)

- **Male** = pin, **female** = socket. Module and ESP32 header pins are male, and breadboard holes take male ends.
- So sensor ↔ breadboard is **M-F**, sensor ↔ ESP32 is **F-F**, and breadboard ↔ breadboard is **M-M**.

## 7. Resistor kit (820 pcs, 41 values, 1 % metal film): Robu SKU R267256

- They come on paper tape strips with the value written on the tape: `R` = Ω (so `10R` = 10 Ω), `K` = kΩ, `M` = MΩ.
- **5-band code:** digit, digit, digit, multiplier, tolerance (brown = 1 %). For example, 10 kΩ = brown-black-black-red-brown and 20 kΩ = red-black-black-red-brown.
- **The current wiring uses no resistors.** The pH divider was dropped after reading the Crowtail schematic (see §4). Keep the kit for a bare DHT22 pull-up or for future sensors.
