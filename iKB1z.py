from microbit import *
try:
    import utime as __utime
except:
    __utime = None

# ---------------------------
# Public constants (enums) - OUTSIDE CLASS
# ---------------------------

# Touch sensor connectors
TOUCH_A = 0
TOUCH_B = 1

# Analog sensor connectors
AN_P0 = 0
AN_P1 = 1
AN_P2 = 2

# Digital sensor connectors
D_P0 = 0
D_P1 = 1
D_P2 = 2

# Servo connectors
SV_P13 = 13
SV_P14 = 14
SV_P15 = 15

# DC motor connectors
M1 = 1
M2 = 2
M12 = 3
M_ALL = 3

# DC motions
FORWARD = 0
BACKWARD = 1
BRAKE = 2
COAST = 3

SPIN_LEFT = 0
SPIN_RIGHT = 1

TURN_LEFT = 0
TURN_RIGHT = 1


class ArtecRobo:
    # ---------------------------
    # Internal pin routing
    # ---------------------------
    __pin_analog = {0: pin0, 1: pin1, 2: pin2}
    __pin_digital = {0: pin0, 1: pin1, 2: pin2}
    __pin_servo = {13: pin13, 14: pin14, 15: pin15}

    # ---------------------------
    # Minimal state (private)
    # ---------------------------
    __led_on = {D_P0: False, D_P1: False, D_P2: False}
    __buzzer_playing = {D_P0: False, D_P1: False, D_P2: False}

    __servo_angle = {SV_P13: 90, SV_P14: 90, SV_P15: 90}

    __dc_speed = {M1: 1023, M2: 1023}
    __dc_state = BRAKE

    # ---------------------------
    # Private timing helpers
    # ---------------------------
    @staticmethod
    def __ticks_us():
        if __utime:
            return __utime.ticks_us()
        return running_time() * 1000

    @staticmethod
    def __ticks_diff(a, b):
        if __utime:
            return __utime.ticks_diff(a, b)
        return a - b

    @classmethod
    def __pulse_in_us(cls, p, level, timeout_us=20000):
        level = 1 if level else 0
        t0 = cls.__ticks_us()

        while p.read_digital() == level:
            if cls.__ticks_diff(cls.__ticks_us(), t0) > timeout_us:
                return -1

        while p.read_digital() != level:
            if cls.__ticks_diff(cls.__ticks_us(), t0) > timeout_us:
                return -1

        t_start = cls.__ticks_us()

        while p.read_digital() == level:
            if cls.__ticks_diff(cls.__ticks_us(), t0) > timeout_us:
                return -1

        t_end = cls.__ticks_us()
        return cls.__ticks_diff(t_end, t_start)

    # ---------------------------
    # Small helpers
    # ---------------------------
    @staticmethod
    def __clamp(x, lo, hi):
        if x < lo:
            return lo
        if x > hi:
            return hi
        return x

    @classmethod
    def __map_0_100_to_0_1023(cls, speed_percent):
        s = cls.__clamp(int(speed_percent), 0, 100)
        return (s * 1023) // 100

    @classmethod
    def __servo_write_deg(cls, p, deg, us_min=500, us_max=2500):
        deg = cls.__clamp(int(deg), 0, 180)
        period_us = 20000
        p.set_analog_period_microseconds(period_us)

        pulse_us = us_min + (us_max - us_min) * deg // 180
        duty = pulse_us * 1023 // period_us
        duty = cls.__clamp(duty, 0, 1023)
        p.write_analog(duty)

    @classmethod
    def __buzzer_on(cls, p, freq_hz):
        f = cls.__clamp(int(freq_hz), 1, 20000)
        p.write_analog(512)
        p.set_analog_period_microseconds(int(1000000 // f))

    @staticmethod
    def __buzzer_off(p):
        p.write_analog(0)
        p.write_digital(0)

    # ---------------------------
    # Sensor APIs (public)
    # ---------------------------
    @classmethod
    def Light(cls, connector):
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def SoundLevel(cls, connector):
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def IR(cls, connector):
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def WaterLevel(cls, connector):
        return cls.__pin_analog[connector].read_analog()

    @classmethod
    def TempC(cls, connector):
        v = cls.__pin_analog[connector].read_analog()
        mv = v * 3300 // 1023
        return (mv - 500) / 10.0

    @classmethod
    def SonarTrigEcho(cls, connector):
        p = cls.__pin_digital[connector]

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

        return (pulse * 343) / 20000.0

    @classmethod
    def IsTouchSensorPressed(cls, connector):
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
        p = cls.__pin_digital[connector]
        p.write_digital(val)
        cls.__led_on[connector] = bool(val & 0x1)

    @classmethod
    def IsLEDOn(cls, connector):
        return bool(cls.__led_on.get(connector, False))

    # ---------------------------
    # Buzzer APIs
    # ---------------------------
    @classmethod
    def Buzzer(cls, connector, freq_hz):
        p = cls.__pin_digital[connector]
        cls.__buzzer_on(p, freq_hz)
        cls.__buzzer_playing[connector] = True

    @classmethod
    def NoBuzzer(cls, connector):
        p = cls.__pin_digital[connector]
        cls.__buzzer_off(p)
        cls.__buzzer_playing[connector] = False

    @classmethod
    def IsBuzzerPlaying(cls, connector):
        return bool(cls.__buzzer_playing.get(connector, False))

    # ---------------------------
    # Servo APIs
    # ---------------------------
    @classmethod
    def Servo(cls, connector, angle):
        a = cls.__clamp(int(angle), 0, 180)
        p = cls.__pin_servo[connector]
        cls.__servo_write_deg(p, a)
        cls.__servo_angle[connector] = a

    @classmethod
    def ServoSpeed(cls, connector, angle, speed):
        spd = cls.__clamp(int(speed), 1, 20)
        a_to = cls.__clamp(int(angle), 0, 180)

        a_from = int(cls.__servo_angle.get(connector, 90))
        diff = abs(a_to - a_from)
        if diff == 0:
            return

        interval = abs(spd - 20) + 3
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
        speed = cls.__map_0_100_to_0_1023(int(speed))
        s = cls.__clamp(int(speed), 0, 1023)
        pwm = 1023 - s

        if connector == M1:
            cls.__dc_speed[M1] = pwm
        if connector == M2:
            cls.__dc_speed[M2] = pwm

        m = int(motion)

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
            else:
                pin8.write_digital(0)
                pin12.write_digital(0)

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
            else:
                pin0.write_digital(0)
                pin16.write_digital(0)

        cls.__dc_state = m

    @classmethod
    def Move(cls, direction, speed):
        cls.SetMotor(M1, direction, speed)
        cls.SetMotor(M2, direction, speed)

    @classmethod
    def Move2(cls, direction, speed1, speed2):
        cls.SetMotor(M1, direction, speed1)
        cls.SetMotor(M2, direction, speed2)

    @classmethod
    def Spin(cls, direction, speed):
        if direction == SPIN_LEFT:
            cls.SetMotor(M1, BACKWARD, speed)
            cls.SetMotor(M2, FORWARD, speed)
        if direction == SPIN_RIGHT:
            cls.SetMotor(M1, FORWARD, speed)
            cls.SetMotor(M2, BACKWARD, speed)

    @classmethod
    def Turn(cls, direction, speed):
        if direction == TURN_LEFT:
            cls.SetMotor(M1, COAST)
            cls.SetMotor(M2, FORWARD, speed)
        if direction == TURN_RIGHT:
            cls.SetMotor(M1, FORWARD, speed)
            cls.SetMotor(M2, COAST)

    @classmethod
    def MotorStop(cls, ch):
        if ch == M1:
            cls.SetMotor(M1, COAST)
        if ch == M2:
            cls.SetMotor(M2, COAST)
        if ch == M_ALL:
            cls.SetMotor(M1, COAST)
            cls.SetMotor(M2, COAST)