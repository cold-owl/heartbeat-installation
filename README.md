# HEARTBEAT — Interactive Biofeedback Installation

A real-time heartbeat-responsive installation combining an ESP32 pulse sensor, WS2812B LED lighting, Python audio synthesis and an animated browser-based aura display.

## Features

- Real-time heart-rate monitoring
- Beat detection using a MAX30100-compatible sensor
- BPM-responsive LED lighting
- Smooth LED colour transitions
- Cinematic ambient audio synthesis
- Synthesized heartbeat sounds
- Abstract animated glowing orb
- Live BPM display
- UDP and WebSocket communication
- Local operation without cloud APIs

## Project Structure

```text
heartbeat/
├── src/
│   └── main.cpp
├── .gitignore
├── audio_engine.py
├── bpm_display.py
├── display_bridge.py
├── index.html
├── platformio.ini
└── requirements.txt
```

## Hardware

- ESP32-C3 SuperMini
- MAX30100-compatible pulse sensor
- WS2812B LED strip
- 74AHCT125 logic-level shifter
- 5V power supply
- Computer for audio processing and visual display

## Software Requirements

- Python 3.11 recommended
- PlatformIO
- Google Chrome or Microsoft Edge
- ESP32 Arduino framework

## Installation

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd heartbeat
```

### 2. Create a Python environment

```bash
python -m venv audio_env
```

Activate it on Windows:

```powershell
.\audio_env\Scripts\activate
```

### 3. Install Python dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Build ESP32 firmware

```bash
pio run
```

### 5. Upload firmware

```bash
pio run -t upload
```

Select the correct serial port if necessary.

## Running the Installation

Use three terminals.

**Terminal 1 — Display bridge**

```bash
python display_bridge.py
```

**Terminal 2 — Audio engine**

```bash
python audio_engine.py
```

**Browser — Visual display**

Open `index.html` in Chrome or Edge.

Press `F` for fullscreen.

The legacy Pygame display can also be launched separately using:

```bash
python bpm_display.py
```

Do not run the legacy display and browser bridge simultaneously because both use UDP port 5055.

## Communication Architecture

```text
MAX30100 Sensor
      |
      v
ESP32-C3
      |
      | Serial (COM port)
      v
Python Audio Engine
      |
      +---- Audio synthesis
      |
      +---- UDP 127.0.0.1:5055
                    |
                    v
              Display Bridge
                    |
                    | WebSocket :8765
                    v
               Browser Aura
```

## Message Protocol

The ESP32 sends:

- `BPM,<value>`
- `BEAT,<timestamp>`

The audio engine forwards these events to the display bridge.

## Important Notes

- Keep `audio_env/` out of GitHub.
- Keep PlatformIO generated files out of GitHub.
- Never commit credentials or API keys.
- This installation is an interactive demonstration, not a medical monitoring device.

## License

Add a suitable open-source license before distributing the project.
