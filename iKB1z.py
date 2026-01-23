from microbit import *
try:
    import utime as __utime
except:
    __utime = None

# ---------------------------
# Public constants (enums) - OUTSIDE CLASS
# ---------------------------

# Touch sensor connectors (active-low inputs on specific pins)
TOUCH_A = 0
TOUCH_B = 1

# Analog sensor connectors (P0/P1/P2 for analog read)
AN_P0 = 0
AN_P1 = 1
AN_P2 = 2

# Digital sensor connectors (P0/P1/P2 for digital read/write)
D_P0 = 0
D_P1 = 1
D_P2 = 2

# Servo connectors (servo output pins)
SV_P13 = 13
SV_P14 = 14
SV_P15 = 15

# DC motor connectors (logical motor channels)
M1 = 1
M2 = 2
M12 = 3
M_ALL = 3

# DC motions (motor direction / stop modes)
FORWARD = 0
BACKWARD = 1
BRAKE = 2
COAST = 3

# Spin / turn directions (for helper motions)
SPIN_LEFT = 0
SPIN_RIGHT = 1

TURN_LEFT = 0
TURN_RIGHT = 1


class ArtecRobo:
    # ---------------------------
    # Internal pin routing (maps connector ids to micro:bit pin objects)
    # ---------------------------
    __pin_analog = {0: pin0, 1: pin1, 2: pin2}          # AN_P0..AN_P2 -> pin0..pin2
    __pin_digital = {0: pin0, 1: pin1, 2: pin2}         # D_P0..D_P2  -> pin0..pin2
    __pin_servo = {13: pin13, 14: pin14, 15: pin15}     # SV_P13..SV_P15 -> pin13..pin15

    # ---------------------------
    # Minimal state (private) - keeps last-known output states
    # ---------------------------
    __led_on = {D_P0: False, D_P1: False, D_P2: False}           # tracks LED on/off per connector
    __buzzer_playing = {D_P0: False, D_P1: False, D_P2: False}   # tracks buzzer activity per connector

    __servo_angle = {SV_P13: 90, SV_P14: 90, SV_P15: 90}         # remembers last servo angle per pin

    __dc_speed = {M1: 1023, M2: 1023}                            # stores motor PWM value per motor
    __dc_state = BRAKE                                           # stores last motor mode (FORWARD/BACKWARD/BRAKE/COAST)

    # ---------------------------
    # Private timing helpers (microsecond timing with utime if available)
    # ---------------------------
    @staticmethod
    def __ticks_us():
        """Return current time in microseconds (utime if present, else running_time*1000)."""
        if __utime:
            return __utime.ticks_us()
        return running_time() * 1000

    @staticmethod
    def __ticks_diff(a, b):
        """Return time difference a-b (utime ticks_diff if present, else plain subtraction)."""
        if __utime:
            return __utime.ticks_diff(a, b)
        return a - b

    @classmethod
    def __pulse_in_us(cls, p, level, timeout_us=20000):
        """
        Measure pulse width in microseconds on pin p at logic level (0/1).
        Returns:
          - pulse width (us) on success
          - -1 on timeout
        """
        level = 1 if level else 0
        t0 = cls.__ticks_us()

        # Wait while pin is already at level (ensure we catch a fresh pulse)
        while p.read_digital() == level:
            if cls.__ticks_diff(cls.__ticks_us(), t0) > timeout_us:
                return -1

        # Wait for pulse to start
        while p.read_digital() != level:
            if cls.__ticks_diff(cls.__ticks_us(), t0) > timeout_us:
                return -1

        t_start = cls.__ticks_us()

        # Wait for pulse to end
        while p.read_digital() == level:
            if cls.__ticks_diff(cls.__ticks_us(), t0) > timeout_us:
                return -1

        t_end = cls.__ticks_us()
        return cls.__ticks_diff(t_end, t_start)

    # ---------------------------
    # Small helpers (math / IO utilities)
    # ---------------------------
    @staticmethod
    def __clamp(x, lo, hi):
        """Clamp x into [lo, hi]."""
        if x < lo:
            return lo
        if x > hi:
            return hi
        return x

    @classmethod
    def __map_0_100_to_0_1023(cls, speed_percent):
        """Map speed 0..100 (%) to PWM duty 0..1023."""
        s = cls.__clamp(int(speed_percent), 0, 100)
        return (s * 1023) // 100

    @classmethod
    def __servo_write_deg(cls, p, deg, us_min=500, us_max=2500):
        """
        Write servo position in degrees on pin p using 50Hz PWM.
        - period: 20ms (20000us)
        - pulse: us_min..us_max mapped from 0..180 degrees
        """
        deg = cls.__clamp(int(deg), 0, 180)
        period_us = 20000
        p.set_analog_period_microseconds(period_us)

        pulse_us = us_min + (us_max - us_min) * deg // 180
        duty = pulse_us * 1023 // period_us
        duty = cls.__clamp(duty, 0, 1023)
        p.write_analog(duty)

    @classmethod
    def __buzzer_on(cls, p, freq_hz):
        """Enable tone output on pin p at freq_hz (best-effort PWM tone)."""
        f = cls.__clamp(int(freq_hz), 1, 20000)
        p.write_analog(512)  # 50% duty
        p.set_analog_period_microseconds(int(1000000 // f))

    @staticmethod
    def __buzzer_off(p):
        """Stop tone output on pin p."""
        p.write_analog(0)
        p.write_digital(0)

    # ---------------------------
    # Sensor APIs (public)
    # ---------------------------
    @classmethod
    def Light(cls, connector):
        """Read light sensor (analog) from AN connector (P0/P1/P2)."""
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def SoundLevel(cls, connector):
        """Read sound level (analog) from AN connector (P0/P1/P2)."""
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def IR(cls, connector):
        """Read IR sensor (analog) from AN connector (P0/P1/P2)."""
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def WaterLevel(cls, connector):
        """Read water level sensor (analog) from AN connector (P0/P1/P2)."""
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def TempC(cls, connector):
        """
        Read temperature sensor (analog) and convert to Celsius.
        Assumes LM35-like scaling: (mV - 500) / 10.
        """
        v = cls.__pin_analog[connector].read_analog()
        mv = v * 3300 // 1023
        return (mv - 500) / 10.0

    @classmethod
    def SonarTrigEcho(cls, connector):
        """
        Ultrasonic distance measurement on one pin (trigger+echo combined).
        Returns:
          - distance in cm (float)
          - -1 on timeout / invalid pulse
        """
        p = cls.__pin_digital[connector]

        # Trigger pulse (10us high)
        p.write_digital(0)
        sleep(2)
        p.write_digital(1)

        t = cls.__ticks_us()
        while cls.__ticks_diff(cls.__ticks_us(), t) < 10:
            pass

        p.write_digital(0)

        pulse = cls.__pulse_in_us(p, 1, timeout_us=20000)
        if pulse <= 0:
            return -1

        # distance(cm) = (pulse_us * speed_of_sound_cm_per_us) / 2
        # speed of sound ~343 m/s => 0.0343 cm/us => /2 => 0.01715 cm/us
        return (pulse * 343) / 20000.0

    @classmethod
    def IsTouchSensorPressed(cls, connector):
        """
        Read touch sensor state.
        - TOUCH_A -> pin5 (active low)
        - TOUCH_B -> pin11 (active low)
        """
        if connector == TOUCH_A:
            return pin5.read_digital() == 0
        if connector == TOUCH_B:
            return pin11.read_digital() == 0
        return False

    # ---------------------------
    # LED APIs
    # ---------------------------
    @classmethod
    def LED(cls, connector, val):
        """Set digital output (LED on/off) on D connector (P0/P1/P2)."""
        p = cls.__pin_digital[connector]
        p.write_digital(val)
        cls.__led_on[connector] = bool(val & 0x1)

    @classmethod
    def IsLEDOn(cls, connector):
        """Return cached LED state for the given connector."""
        return bool(cls.__led_on.get(connector, False))

    # ---------------------------
    # Buzzer APIs
    # ---------------------------
    @classmethod
    def Buzzer(cls, connector, freq_hz):
        """Start buzzer/tone on D connector at freq_hz."""
        p = cls.__pin_digital[connector]
        cls.__buzzer_on(p, freq_hz)
        cls.__buzzer_playing[connector] = True

    @classmethod
    def NoBuzzer(cls, connector):
        """Stop buzzer/tone on D connector."""
        p = cls.__pin_digital[connector]
        cls.__buzzer_off(p)
        cls.__buzzer_playing[connector] = False

    @classmethod
    def IsBuzzerPlaying(cls, connector):
        """Return cached buzzer playing state for the given connector."""
        return bool(cls.__buzzer_playing.get(connector, False))

    # ---------------------------
    # Servo APIs
    # ---------------------------
    @classmethod
    def Servo(cls, connector, angle):
        """Set servo angle (0..180) on SV connector pin (P13/P14/P15)."""
        a = cls.__clamp(int(angle), 0, 180)
        p = cls.__pin_servo[connector]
        cls.__servo_write_deg(p, a)
        cls.__servo_angle[connector] = a

    @classmethod
    def ServoSpeed(cls, connector, angle, speed):
        """
        Move a servo gradually to target angle with a simple speed parameter.
        - speed: 1..20 (higher = faster)
        """
        spd = cls.__clamp(int(speed), 1, 20)
        a_to = cls.__clamp(int(angle), 0, 180)

        a_from = int(cls.__servo_angle.get(connector, 90))
        diff = abs(a_to - a_from)
        if diff == 0:
            return

        interval = abs(spd - 20) + 3  # ms delay per degree step
        step = 1 if (a_to - a_from) > 0 else -1

        p = cls.__pin_servo[connector]
        a = a_from
        for _ in range(diff):
            a += step
            cls.__servo_write_deg(p, a)
            sleep(interval)

        cls.__servo_angle[connector] = a_to

    @classmethod
    def AsyncMoveServoMotor(cls, speed, angle13, angle14, angle15):
        """
        Move 3 servos together "asynchronously" so they finish at the same time.
        Uses a simple error-accumulation approach (like Bresenham).
        """
        spd = cls.__clamp(int(speed), 1, 20)
        a13 = cls.__clamp(int(angle13), 0, 180)
        a14 = cls.__clamp(int(angle14), 0, 180)
        a15 = cls.__clamp(int(angle15), 0, 180)

        interval = abs(spd - 20) + 3

        cur13 = int(cls.__servo_angle.get(SV_P13, 90))
        cur14 = int(cls.__servo_angle.get(SV_P14, 90))
        cur15 = int(cls.__servo_angle.get(SV_P15, 90))

        d13 = abs(a13 - cur13)
        d14 = abs(a14 - cur14)
        d15 = abs(a15 - cur15)
        maxd = max(d13, d14, d15)
        if maxd == 0:
            return

        dir13 = 1 if a13 >= cur13 else -1
        dir14 = 1 if a14 >= cur14 else -1
        dir15 = 1 if a15 >= cur15 else -1

        p13 = cls.__pin_servo[SV_P13]
        p14 = cls.__pin_servo[SV_P14]
        p15 = cls.__pin_servo[SV_P15]

        e13 = 0
        e14 = 0
        e15 = 0

        for _ in range(maxd):
            if d13:
                e13 += d13
                if e13 >= maxd:
                    e13 -= maxd
                    cur13 += dir13
                    cls.__servo_write_deg(p13, cur13)

            if d14:
                e14 += d14
                if e14 >= maxd:
                    e14 -= maxd
                    cur14 += dir14
                    cls.__servo_write_deg(p14, cur14)

            if d15:
                e15 += d15
                if e15 >= maxd:
                    e15 -= maxd
                    cur15 += dir15
                    cls.__servo_write_deg(p15, cur15)

            sleep(interval)

        cls.__servo_angle[SV_P13] = a13
        cls.__servo_angle[SV_P14] = a14
        cls.__servo_angle[SV_P15] = a15

    # ---------------------------
    # DC Motor APIs
    # ---------------------------
    @classmethod
    def SetMotor(cls, connector, motion=COAST, speed=0):
        """
        Drive a DC motor channel with a motion mode and speed.
        - connector: M1 or M2
        - motion: FORWARD / BACKWARD / BRAKE / COAST
        - speed: 0..100 (%)
        Note: PWM is inverted here (pwm = 1023 - mapped_speed) based on driver wiring.
        """
        speed = cls.__map_0_100_to_0_1023(int(speed))
        s = cls.__clamp(int(speed), 0, 1023)
        pwm = 1023 - s  # inverted PWM (driver-dependent)

        # Cache PWM per motor (used when calling with different motion values)
        if connector == M1:
            cls.__dc_speed[M1] = pwm
        if connector == M2:
            cls.__dc_speed[M2] = pwm

        m = int(motion)

        # Motor 1 wiring: DIR/PWM on pin8 and pin12 (per your mapping)
        if connector == M1:
            sp = int(cls.__dc_speed[M1])
            if m == FORWARD:
                pin8.write_digital(1)
                pin12.write_analog(sp)
            elif m == BACKWARD:
                pin8.write_analog(sp)
                pin12.write_digital(1)
            elif m == BRAKE:
                pin8.write_digital(1)
                pin12.write_digital(1)
            else:  # COAST
                pin8.write_digital(0)
                pin12.write_digital(0)

        # Motor 2 wiring: DIR/PWM on pin0 and pin16 (per your mapping)
        if connector == M2:
            sp = int(cls.__dc_speed[M2])
            if m == FORWARD:
                pin0.write_digital(1)
                pin16.write_analog(sp)
            elif m == BACKWARD:
                pin0.write_analog(sp)
                pin16.write_digital(1)
            elif m == BRAKE:
                pin0.write_digital(1)
                pin16.write_digital(1)
            else:  # COAST
                pin0.write_digital(0)
                pin16.write_digital(0)

        cls.__dc_state = m

    @classmethod
    def Move(cls, direction, speed):
        """Drive both motors in the same direction at the same speed (%)."""
        cls.SetMotor(M1, direction, speed)
        cls.SetMotor(M2, direction, speed)

    @classmethod
    def Move2(cls, direction, speed1, speed2):
        """Drive both motors in the same direction with independent speeds (%)."""
        cls.SetMotor(M1, direction, speed1)
        cls.SetMotor(M2, direction, speed2)

    @classmethod
    def Spin(cls, direction, speed):
        """Spin in place by driving motors in opposite directions."""
        if direction == SPIN_LEFT:
            cls.SetMotor(M1, BACKWARD, speed)
            cls.SetMotor(M2, FORWARD, speed)
        if direction == SPIN_RIGHT:
            cls.SetMotor(M1, FORWARD, speed)
            cls.SetMotor(M2, BACKWARD, speed)

    @classmethod
    def Turn(cls, direction, speed):
        """Arc turn by coasting one motor and driving the other forward."""
        if direction == TURN_LEFT:
            cls.SetMotor(M1, COAST)
            cls.SetMotor(M2, FORWARD, speed)
        if direction == TURN_RIGHT:
            cls.SetMotor(M1, FORWARD, speed)
            cls.SetMotor(M2, COAST)

    @classmethod
    def MotorStop(cls, ch):
        """Stop motor(s) by setting COAST."""
        if ch == M1:
            cls.SetMotor(M1, COAST)
        if ch == M2:
            cls.SetMotor(M2, COAST)
        if ch == M_ALL:
            cls.SetMotor(M1, COAST)
            cls.SetMotor(M2, COAST)

    # ---------------------------
    # Public API (short movement helpers)
    # ---------------------------
    # These are convenience wrappers around Move/Move2/Turn/Spin.
    # If t_sec > 0, the robot runs for that duration (seconds).
    # Note: these functions do not auto-stop at the end; call ao() if needed.

    def fd(self, spd, t_sec=0):
        """Move forward at spd (%). Optional duration in seconds."""
        self.Move(FORWARD, spd)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def fd2(self, spd1, spd2, t_sec=0):
        """Move forward with independent left/right speeds (%). Optional duration in seconds."""
        self.Move2(FORWARD, spd1, spd2)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def bk(self, spd, t_sec=0):
        """Move backward at spd (%). Optional duration in seconds."""
        self.Move(BACKWARD, spd)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def bk2(self, spd1, spd2, t_sec=0):
        """Move backward with independent left/right speeds (%). Optional duration in seconds."""
        self.Move2(BACKWARD, spd1, spd2)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def sl(self, spd, t_sec=0):
        """Spin left (in-place rotation) at spd (%). Optional duration in seconds."""
        self.Spin(SPIN_LEFT, spd)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def sr(self, spd, t_sec=0):
        """Spin right (in-place rotation) at spd (%). Optional duration in seconds."""
        self.Spin(SPIN_RIGHT, spd)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def tl(self, spd, t_sec=0):
        """Turn left (arc turn) at spd (%). Optional duration in seconds."""
        self.Turn(TURN_LEFT, spd)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def tr(self, spd, t_sec=0):
        """Turn right (arc turn) at spd (%). Optional duration in seconds."""
        self.Turn(TURN_RIGHT, spd)
        if t_sec > 0:
            sleep(t_sec * 1000)

    def ao(self, t_sec=0):
        """All stop (stop both motors). Optional wait time in seconds."""
        self.MotorStop(M_ALL)
        if t_sec > 0:
            sleep(t_sec * 1000)
