
#include <Arduino.h>
#include <Wire.h>
#include <FastLED.h>
#include "MAX30100_PulseOximeter.h"

// ---------------- HARDWARE ----------------

#define SDA_PIN 4
#define SCL_PIN 5
#define LED_PIN 3

#define NUM_LEDS 300
#define BRIGHTNESS 100
#define FRAME_INTERVAL 20

CRGB leds[NUM_LEDS];
PulseOximeter pox;

// ---------------- HEARTBEAT TRACKING ----------------

volatile uint32_t beatCount = 0;
volatile uint32_t lastBeatTimestamp = 0;

uint32_t sentBeatCount = 0;
uint32_t displayedBeatCount = 0;

// ---------------- BPM TRACKING ----------------

float smoothBpm = 0;
bool bpmAvailable = false;

uint32_t lastValidBpm = 0;
uint32_t lastBpmSend = 0;

bool bpmWasSent = false;

// ---------------- LED ANIMATION ----------------

uint32_t lastFrame = 0;
uint32_t beatStart = 0;

bool beatActive = false;

uint8_t swirlPhase = 0;

CRGB currentColor = CRGB(35, 65, 150);

// Heartbeat animation timing
#define FIRST_BEAT_DURATION 140
#define SECOND_BEAT_DELAY 220
#define SECOND_BEAT_DURATION 130

#define FIRST_THUMP_STRENGTH 85
#define SECOND_THUMP_STRENGTH 45

#define RESTING_BRIGHTNESS 150

// ---------------- SENSOR CALLBACK ----------------

void onBeatDetected() {
    lastBeatTimestamp = millis();
    beatCount++;
}

// ---------------- BPM COLOURS ----------------

CRGB getHeartColor(float bpm) {

    if (bpm < 60)
        return CRGB(35, 100, 255);

    if (bpm < 80)
        return CRGB(0, 220, 145);

    if (bpm < 100)
        return CRGB(255, 190, 35);

    if (bpm < 120)
        return CRGB(255, 85, 20);

    return CRGB(255, 20, 65);
}

// ---------------- HEARTBEAT LIGHT INTENSITY ----------------

uint8_t getHeartbeatBrightness(uint32_t now) {

    if (!beatActive)
        return 0;

    uint32_t elapsed = now - beatStart;

    // First stronger pulse
    if (elapsed < FIRST_BEAT_DURATION) {

        return FIRST_THUMP_STRENGTH -
            (elapsed * FIRST_THUMP_STRENGTH /
            FIRST_BEAT_DURATION);
    }

    // Gap between pulses
    if (elapsed < SECOND_BEAT_DELAY)
        return 0;

    // Second softer pulse
    if (elapsed < SECOND_BEAT_DELAY + SECOND_BEAT_DURATION) {

        uint32_t t = elapsed - SECOND_BEAT_DELAY;

        return SECOND_THUMP_STRENGTH -
            (t * SECOND_THUMP_STRENGTH /
            SECOND_BEAT_DURATION);
    }

    beatActive = false;

    return 0;
}

// ---------------- SEND DATA TO PC ----------------

void sendSerialEvents() {

    uint32_t currentBeatCount = beatCount;
    uint32_t timestamp = lastBeatTimestamp;

    // Send newly detected heartbeat events
    if (currentBeatCount != sentBeatCount) {

        while (sentBeatCount != currentBeatCount) {

            Serial.print("BEAT,");
            Serial.println(timestamp);

            sentBeatCount++;
        }
    }

    // Send BPM twice per second
    uint32_t now = millis();

    if (now - lastBpmSend >= 500) {

        lastBpmSend = now;

        if (bpmAvailable) {

            Serial.print("BPM,");
            Serial.println(smoothBpm, 1);

            bpmWasSent = true;
        }

        else if (bpmWasSent && now - lastValidBpm > 5000) {

            Serial.println("BPM,0");

            bpmWasSent = false;
        }
    }
}

// ---------------- LED ANIMATION ----------------

void updateLights() {

    uint32_t now = millis();

    if (now - lastFrame < FRAME_INTERVAL)
        return;

    lastFrame = now;

    // Independent LED event counter
    uint32_t currentBeatCount = beatCount;

    if (displayedBeatCount != currentBeatCount) {

        displayedBeatCount = currentBeatCount;

        beatStart = now;
        beatActive = true;
    }

    // Smooth BPM colour transitions
    CRGB targetColor = bpmAvailable
        ? getHeartColor(smoothBpm)
        : CRGB(35, 65, 150);

    nblend(currentColor, targetColor, 4);

    // Continuous aurora movement
    swirlPhase += 2;

    uint8_t pulse = getHeartbeatBrightness(now);

    for (int i = 0; i < NUM_LEDS; i++) {

        uint8_t position = (i * 256UL) / NUM_LEDS;

        uint8_t wave1 = sin8(position * 2 + swirlPhase);

        uint8_t wave2 = sin8(
            position * 3 - swirlPhase * 2 + 70
        );

        CRGB base = blend(
            CRGB(2, 5, 25),
            currentColor,
            wave1
        );

        CRGB aurora = blend(
            CRGB(0, 100, 180),
            CRGB(100, 20, 190),
            wave2
        );

        aurora.nscale8_video(65);

        base += aurora;

        // Heartbeat brightness
        uint8_t brightness = qadd8(
            RESTING_BRIGHTNESS,
            pulse
        );

        base.nscale8_video(brightness);

        // Subtle white heartbeat accent
        if (pulse > 0) {

            CRGB flash = CRGB(100, 100, 100);

            flash.nscale8_video(pulse / 3);

            base += flash;
        }

        leds[i] = base;
    }

    FastLED.show();
}

// ---------------- SETUP ----------------

void setup() {

    Serial.begin(115200);

    delay(1500);

    Wire.begin(SDA_PIN, SCL_PIN);
    Wire.setClock(100000);

    FastLED.addLeds<WS2812B, LED_PIN, GRB>(
        leds,
        NUM_LEDS
    );

    FastLED.setBrightness(BRIGHTNESS);
    FastLED.clear(true);

    if (!pox.begin()) {

        Serial.println("SENSOR INITIALIZATION FAILED!");

        while (true)
            delay(1000);
    }

    pox.setIRLedCurrent(MAX30100_LED_CURR_7_6MA);

    pox.setOnBeatDetectedCallback(onBeatDetected);

    Serial.println("HEARTBEAT_ORB_READY");
}

// ---------------- MAIN LOOP ----------------

void loop() {

    // Keep sensor processing continuous
    pox.update();

    float bpm = pox.getHeartRate();

    // Accept plausible sensor readings
    if (bpm >= 40 && bpm <= 200) {

        if (!bpmAvailable) {

            smoothBpm = bpm;
            bpmAvailable = true;
        }

        else {

            smoothBpm =
                smoothBpm * 0.85f +
                bpm * 0.15f;
        }

        lastValidBpm = millis();
    }

    // Signal timeout
    if (bpmAvailable && millis() - lastValidBpm > 5000) {

        bpmAvailable = false;
    }

    // Send events to PC
    sendSerialEvents();

    // Update lighting independently
    updateLights();
}
