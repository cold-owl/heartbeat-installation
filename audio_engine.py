
import time
import threading
import queue
import socket

import numpy as np
import sounddevice as sd
import serial


# ==========================================
# CONFIGURATION
# ==========================================

SERIAL_PORT = "COM10"
BAUD_RATE = 115200

SAMPLE_RATE = 48000
CHANNELS = 2
BLOCK_SIZE = 256

MASTER_VOLUME = 0.75

# BPM display communication
DISPLAY_ADDRESS = ("127.0.0.1", 5055)


# ==========================================
# COMMUNICATION
# ==========================================

events = queue.Queue()
running = True

# UDP socket for sending data to bpm_display.py
display_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_DGRAM
)


def send_to_display(message):
    """Forward ESP32 data to the visual display."""
    try:
        display_socket.sendto(
            message.encode("utf-8"),
            DISPLAY_ADDRESS
        )
        print(f"[UDP SENT] {message}")

    except OSError as error:
        print("[UDP ERROR]", error)


def serial_reader():
    global running

    while running:
        try:
            print(f"Connecting to ESP32 on {SERIAL_PORT}...")

            with serial.Serial(
                SERIAL_PORT,
                BAUD_RATE,
                timeout=0.2
            ) as ser:

                print("ESP32 connected!")
                print("Listening for heartbeat data...")

                while running:
                    line = ser.readline().decode(
                        "utf-8",
                        errors="ignore"
                    ).strip()

                    if not line:
                        continue

                    print("[ESP32]", line)

                    parts = line.split(",")

                    if len(parts) != 2:
                        continue

                    try:
                        if parts[0] == "BPM":
                            bpm = float(parts[1])

                            if 0 <= bpm <= 250:
                                events.put(("bpm", bpm))

                                # Forward BPM to visual display
                                send_to_display(f"BPM,{bpm}")

                        elif parts[0] == "BEAT":
                            timestamp = int(parts[1])

                            events.put(("beat", timestamp))

                            # Forward beat event to visual display
                            send_to_display(f"BEAT,{timestamp}")

                    except ValueError:
                        continue

        except serial.SerialException as error:
            print("Serial connection error:", error)
            time.sleep(2)

        except Exception as error:
            print("Communication error:", error)
            time.sleep(2)


# ==========================================
# AUDIO ENGINE STATE
# ==========================================

sample_clock = 0

current_bpm = 0.0
target_bpm = 0.0

energy = 0.25
target_energy = 0.25

# Scheduled pulses: (sample position, relative strength)
scheduled_pulses = []

beat_count = 0


# ==========================================
# HEARTBEAT SOUND
# ==========================================

def add_heartbeat(start_sample):

    # Main LUB
    scheduled_pulses.append(
        (start_sample, 1.0)
    )

    # Softer DUB, 200 ms later
    scheduled_pulses.append(
        (
            start_sample + int(0.20 * SAMPLE_RATE),
            0.60
        )
    )


def generate_pulse(t, strength):

    # Fast attack and natural heartbeat decay
    envelope = (
        (1.0 - np.exp(-t / 0.003))
        * np.exp(-t / 0.11)
    )

    # Low body
    low = np.sin(
        2 * np.pi * (75.0 * t - 20.0 * t * t)
    )

    # Audible mid-frequency thump
    mid = np.sin(
        2 * np.pi * 155.0 * t
    )

    # Short, higher-frequency impact
    impact_envelope = np.exp(-t / 0.018)
    impact = np.sin(2 * np.pi * 260.0 * t)

    sound = (
        0.35 * low
        + 0.65 * mid
        + 0.20 * impact_envelope * impact
    )

    return 0.90 * strength * envelope * sound


# ==========================================
# CINEMATIC SOUND GENERATOR
# ==========================================

def audio_callback(outdata, frames, time_info, status):

    global sample_clock
    global current_bpm, target_bpm
    global energy, target_energy
    global scheduled_pulses
    global beat_count

    if status:
        pass

    # --------------------------------------
    # Process incoming ESP32 messages
    # --------------------------------------

    while True:
        try:
            event_type, value = events.get_nowait()

        except queue.Empty:
            break

        if event_type == "bpm":

            if 0 <= value <= 200:
                target_bpm = value

        elif event_type == "beat":

            add_heartbeat(sample_clock)

            beat_count += 1

            if beat_count % 10 == 0:
                print(
                    f"[AUDIO] {beat_count} heartbeat events received"
                )

    # --------------------------------------
    # Create audio timeline
    # --------------------------------------

    positions = sample_clock + np.arange(
        frames,
        dtype=np.float64
    )

    t = positions / SAMPLE_RATE

    # --------------------------------------
    # Smooth BPM and atmosphere changes
    # --------------------------------------

    current_bpm += (
        target_bpm - current_bpm
    ) * 0.025

    if current_bpm <= 0:

        target_energy = 0.20

    else:

        normalized = np.clip(
            (current_bpm - 55.0) / 70.0,
            0.0,
            1.0
        )

        target_energy = 0.25 + normalized * 0.45

    energy += (
        target_energy - energy
    ) * 0.015

    # --------------------------------------
    # Layer 1: Deep cinematic drone
    # --------------------------------------

    drone = (
        0.30 * np.sin(2 * np.pi * 55.0 * t)
        +
        0.15 * np.sin(2 * np.pi * 82.41 * t)
    )

    # --------------------------------------
    # Layer 2: Evolving musical pads
    # --------------------------------------

    slow_motion = np.sin(
        2 * np.pi * 0.055 * t
    )

    pad1 = np.sin(
        2 * np.pi * (
            110.0 * t + 1.4 * slow_motion
        )
    )

    pad2 = np.sin(
        2 * np.pi * (
            164.81 * t
            + 1.0 * np.sin(2 * np.pi * 0.037 * t)
        )
    )

    pad3 = np.sin(
        2 * np.pi * 220.0 * t
    )

    pads = (
        0.18 * pad1
        +
        0.13 * pad2
        +
        0.06 * pad3
    )

    # --------------------------------------
    # Layer 3: Airy shimmer
    # --------------------------------------

    shimmer_motion = (
        0.5 + 0.5 * np.sin(
            2 * np.pi * 0.09 * t
        )
    )

    shimmer = (
        0.045
        * shimmer_motion
        * np.sin(2 * np.pi * 440.0 * t)
    )

    # --------------------------------------
    # Layer 4: Heartbeat accents
    # --------------------------------------

    bass = np.zeros(
        frames,
        dtype=np.float64
    )

    block_end = sample_clock + frames

    remaining = []

    for pulse_start, strength in scheduled_pulses:

        pulse_end = pulse_start + int(
            0.35 * SAMPLE_RATE
        )

        # Pulse is scheduled for a future audio block
        if pulse_start >= block_end:

            remaining.append(
                (pulse_start, strength)
            )

            continue

        # Pulse has already finished
        if pulse_end <= sample_clock:
            continue

        elapsed_samples = positions - pulse_start

        valid = elapsed_samples >= 0

        if np.any(valid):

            pulse_time = (
                elapsed_samples[valid] / SAMPLE_RATE
            )

            bass[valid] += generate_pulse(
                pulse_time,
                strength
            )

        # Preserve unfinished pulse for next block
        if pulse_end > block_end:

            remaining.append(
                (pulse_start, strength)
            )

    scheduled_pulses = remaining

    # --------------------------------------
    # Combine continuous soundscape
    # --------------------------------------

    atmosphere = (
        drone * 0.18
        +
        pads * (0.10 + energy * 0.10)
        +
        shimmer
    )

    # Stereo output
    left = atmosphere + bass
    right = atmosphere * 0.96 + bass

    # Master volume
    outdata[:, 0] = np.clip(
        left * MASTER_VOLUME,
        -0.95,
        0.95
    ).astype(np.float32)

    outdata[:, 1] = np.clip(
        right * MASTER_VOLUME,
        -0.95,
        0.95
    ).astype(np.float32)

    sample_clock += frames


# ==========================================
# MAIN
# ==========================================

def main():

    global running

    print("----------------------------------")
    print(" HEARTBEAT CINEMATIC AUDIO ENGINE")
    print("----------------------------------")

    print("Serial port:", SERIAL_PORT)
    print("Display destination:", DISPLAY_ADDRESS)
    print("Starting audio engine...")

    reader = threading.Thread(
        target=serial_reader,
        daemon=True
    )

    reader.start()

    try:

        with sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            blocksize=BLOCK_SIZE,
            latency="low",
            callback=audio_callback
        ):

            print("Audio engine running!")
            print("Waiting for heartbeat...")
            print("Press Ctrl+C to stop.")

            while True:
                time.sleep(0.1)

    except KeyboardInterrupt:

        print("\nStopping audio engine...")

    except Exception as error:

        print("\nAudio engine error:", error)

    finally:

        running = False
        display_socket.close()

        print("Audio engine stopped.")


if __name__ == "__main__":
    main()
