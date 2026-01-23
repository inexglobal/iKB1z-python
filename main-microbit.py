# ===========================
# File: main.py
# ===========================
# Change main-microbit.py to main.py first.
# iKB1z QC / test script for micro:bit
# Focus: validate basic functions and periodically read ADC0..ADC7.
#
# What this test covers:
# 1) Servo outputs SV10..SV15 (set fixed angles)
# 2) Motor group commands (Motor forward/backward, Spin left/right, Stop)
# 3) Per-cycle motor speed ramp on M3/M4 using SetMotor()
# 4) Periodic ADC scan (ADC0..ADC7) and print to serial console
#
# Notes:
# - If your board is configured to I2C address 0x49 (jumper/open), use:
#     kb = iKB1z(IKB1Z_0X49)
# - If you see unexpected behavior, try running a minimal test first
#   (e.g., only ADC or only motors) to isolate the subsystem.

from microbit import *
from iKB1z import *

# Create iKB1z object (default I2C address: 0x48)
# IMPORTANT:
# - If your scan shows 0x49, change to: kb = iKB1z(IKB1Z_0X49)
kb = iKB1z()

# ---------------------------
# Servo test (one-time setup)
# ---------------------------
# Set 6 servo channels to fixed angles as a quick output check.
kb.Servo(SV10, 15)
kb.Servo(SV11, 45)
kb.Servo(SV12, 75)
kb.Servo(SV13, 105)
kb.Servo(SV14, 135)
kb.Servo(SV15, 165)

# ---------------------------
# Motor / Spin quick test
# ---------------------------
# Run a short sequence to validate motor control commands.
display.show(Image.SQUARE)
kb.Motor(FORWARD, 50)
sleep(500)

display.show(Image.NO)
kb.Motor(BACKWARD, 50)
sleep(500)

display.show(Image.YES)
kb.Spin(SPIN_LEFT, 50)
sleep(500)

display.show(Image.TRIANGLE)
kb.Spin(SPIN_RIGHT, 50)
sleep(500)

kb.MotorStop(M_ALL)
sleep(500)

# ---------------------------
# Periodic QC loop
# ---------------------------
t0 = running_time()  # time reference for 500ms tick
ft = 0               # frame / tick counter
dir_motor = 0        # 0=FORWARD, 1=BACKWARD (matches iKB1z constants)

while True:
    t = running_time()

    # Run this block every 500ms
    if t - t0 >= 500:
        t0 = t
        ft += 1

        # Toggle direction every tick
        dir_motor ^= 1

        # Simple speed ramp: 0, 25, 50, 75, 100, then repeat
        spd = (ft % 5) * 25

        # Drive two motor channels (M3 and M4) with the same direction/speed
        kb.SetMotor(M3, dir_motor, spd)
        kb.SetMotor(M4, dir_motor, spd)

        # Visual marker: we are about to read ADC
        display.show(Image.DIAMOND)

        # ---------------------------
        # ADC scan (ADC0..ADC7)
        # ---------------------------
        # Labels for printing (ADC0..ADC7)
        adc_labels = ["ADC{}".format(ch) for ch in range(8)]

        # Read 8 channels using channel-index style: 0..7
        # (Your iKB1z.ADC() also supports command-byte style ADC0..ADC7 if enabled)
        adc_values = [kb.ADC(ch) for ch in range(8)]

        # Visual marker: ADC read completed
        display.show(Image.YES)

        # Print results to the serial console
        print("ADC0-7 Read Test")
        print("[" + ", ".join(adc_labels) + "]")
        print("[" + ", ".join("{:4d}".format(v) for v in adc_values) + "]")
        print()
