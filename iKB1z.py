# ===========================
# File: iKB1z.py
# ===========================
# iKB1z MicroPython port (instance-based I2C address selection)
# Public methods use PascalCase (leading capital).
#
# This module is a MicroPython translation of the MakeCode (PXT) extension for iKB1z.
# It communicates with the iKB1z controller board over I2C and provides APIs for:
# - Digital OUT/IN (with optional pull-up)
# - Servo channel control (SV10..SV15)
# - ADC reads (ADC0..ADC7) via I2C command bytes
# - Motor control (group motor, per-channel motor, spin, turn, stop)
# - Optional serial bridge helpers (SerialAvailable / SerialRead)
#
# Key stability notes (ADC-related):
# - Some boards/firmwares may hang (block) on a 16-bit I2C read if the device does not
#   respond as expected. For this reason:
#   * We provide a presence check (__present) using i2c.scan()
#   * ADC() supports a "settle_ms" delay between command write and read (default 0)
#   * ADC() tries two command framings:
#       A) write 1 byte command, then read 2 bytes
#       B) write 2 bytes (cmd<<8), then read 2 bytes
#
# Notes:
# - SerialAvailable() returns True/False
# - SerialWrite() is currently commented out (disabled)
import os

__board_name = os.uname().machine

if "micro:bit" in __board_name:
    from microbit import i2c, sleep
else:
    from machine import I2C
    from time import sleep
    if "KidBright32" in __board_name:
        i2c1 = I2C(1, scl=Pin(5), sda=Pin(4), freq=100000)
    elif "KidMotor V4" in __board_name:
        i2c1 = I2C(0, scl=Pin(5), sda=Pin(4), freq=100000)
    elif "Mbits" in __board_name:
        i2c1 = I2C(0, scl=Pin(21), sda=Pin(22), freq=100000)
    else:
        i2c1 = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)

# If use IPST-WIFI, uncomment the under this line and comment the above line
# from machine import *

# ---------------------------
# Public constants (enums)
# ---------------------------

# I2C address options (set by jumper on the iKB1z board)
IKB1Z_0X48 = 0x48
IKB1Z_0X49 = 0x49

# ADC command bytes (as defined in the original MakeCode enum)
ADC0 = 0x80
ADC1 = 0x90
ADC2 = 0xA0
ADC3 = 0xB0
ADC4 = 0xC0
ADC5 = 0xD0
ADC6 = 0xE0
ADC7 = 0xF0

# Digital pin index mapping for the board I/O API (D0..D7)
D0 = 0
D1 = 1
D2 = 2
D3 = 3
D4 = 4
D5 = 5
D6 = 6
D7 = 7

# Digital output states
OFF = 0
ON = 1

# Servo channel command bytes (high byte values in the original protocol)
SV10 = 0x41
SV11 = 0x42
SV12 = 0x44
SV13 = 0x48
SV14 = 0x50
SV15 = 0x60
SV_ALL = 0x7F

# Motor channel command bytes (high byte values in the original protocol)
M1 = 0x21
M2 = 0x22
M3 = 0x24
M4 = 0x28
M12 = 0x23
M_ALL = 0x2F

# Motor direction values
FORWARD = 0
BACKWARD = 1

# Turn direction values
TURN_LEFT = 0
TURN_RIGHT = 1

# Spin direction values
SPIN_LEFT = 0
SPIN_RIGHT = 1


class iKB1z:
    def __init__(self, i2c_address=IKB1Z_0X48, uart_baud=9600):
        """
        Create an iKB1z object with a selectable I2C address.

        i2c_address:
          - 0x48 when the board jumper is CLOSED (default)
          - 0x49 when the board jumper is OPEN

        uart_baud:
          - Used only for the (optional) serial bridge commands.
        """
        if "micro:bit" in __board_name:
            self.IsMicroBit = True
        else:
            self.IsMicroBit = False
        self.ADDR = int(i2c_address)
        self.UART_BAUD_TYPE = 0
        self.SetUartBaud(uart_baud)
        self.Reset()

        # Optional (disabled here):
        # Re-initialize the I2C frequency to improve compatibility on some boards.
        # Lower frequencies can be more stable on long wires / noisy setups.
        #
        # Example:
        #   i2c.init(freq=50000)   # 50 kHz (stable, slower)
        #   i2c.init(freq=100000)  # 100 kHz (default-like)
        #
        # try:
        #     i2c.init(freq=int(i2c_freq))
        # except:
        #     pass

    # ---------------------------
    # Private helpers (internal utilities; not part of the public API)
    # ---------------------------
    def __clamp(self, x, lo, hi):
        """Clamp integer x to the inclusive range [lo, hi]."""
        if x < lo:
            return lo
        if x > hi:
            return hi
        return x

    def __present(self):
        """
        Quick device presence check.
        - Uses i2c.scan() to see if the current address ACKs.
        - This adds overhead and may feel like a small delay.
        """
        try:
            return self.ADDR in i2c.scan()
        except:
            # If scan is not available or fails, assume present to avoid blocking usage.
            return True

    def __write_buf(self, b, repeat=False):
        """
        Write a raw buffer to the device.
        repeat=False means STOP condition after write.
        Returns True on success, False on I2C error.
        """
        try:
            i2c.write(self.ADDR, b, repeat=bool(repeat))
            return True
        except OSError:
            return False

    def __write_u16be(self, value, repeat=False):
        """
        Write a 16-bit unsigned integer in BIG-ENDIAN order.
        Returns True on success, False on I2C error.
        """
        v = int(value) & 0xFFFF
        try:
            i2c.write(
                self.ADDR,
                bytes([(v >> 8) & 0xFF, v & 0xFF]),
                repeat=bool(repeat)
            )
            return True
        except OSError:
            return False

    def __write_u8(self, value, repeat=False):
        """
        Write a single byte (0..255).
        Returns True on success, False on I2C error.
        """
        try:
            i2c.write(self.ADDR, bytes([int(value) & 0xFF]), repeat=bool(repeat))
            return True
        except OSError:
            return False

    def __read_u8(self, repeat=False):
        """
        Read 1 byte from the device.
        Returns 0..255 on success, -1 on I2C error.
        """
        try:
            return i2c.read(self.ADDR, 1, repeat=bool(repeat))[0]
        except OSError:
            return -1

    def __read_u16be(self, repeat=False):
        """
        Read 2 bytes and return a 16-bit BIG-ENDIAN integer.
        Returns 0..65535 on success, -1 on I2C error.
        """
        try:
            data = i2c.read(self.ADDR, 2, repeat=bool(repeat))
            return (data[0] << 8) | data[1]
        except OSError:
            return -1

    def __to_bytes(self, buf):
        """
        Convert common input types to bytes:
        - str -> UTF-8 bytes
        - bytes/bytearray -> bytes
        - list/iterable of ints -> bytes
        """
        if isinstance(buf, str):
            return buf.encode("utf-8")
        if isinstance(buf, (bytes, bytearray)):
            return bytes(buf)
        return bytes([int(x) & 0xFF for x in buf])

    # ---------------------------
    # Public API (PascalCase)
    # ---------------------------
    def SetAddress(self, address):
        """Change the I2C address used by this instance."""
        self.ADDR = int(address)

    def Out(self, p, st):
        """
        Digital output control.

        p: digital pin index (0..7)
        st: output state (OFF=0, ON=1)

        Protocol:
          write UInt16BE value = ((8 + p) << 8) | st
        """
        p = self.__clamp(int(p), 0, 7)
        st = 1 if int(st) else 0
        self.__write_u16be(((8 + p) << 8) | st)

    def In(self, p):
        """
        Digital input read (no pull-up).

        p: digital pin index (0..7)

        Protocol:
          write UInt16BE value = ((8 + p) << 8) | 2
          read  UInt8 value
        """
        p = self.__clamp(int(p), 0, 7)
        if not self.__write_u16be(((8 + p) << 8) | 2):
            return -1
        return self.__read_u8()

    def InPullUp(self, p):
        """
        Digital input read with pull-up enabled.

        p: digital pin index (0..7)

        Protocol:
          write UInt16BE value = ((8 + p) << 8) | 3
          read  UInt8 value
        """
        p = self.__clamp(int(p), 0, 7)
        if not self.__write_u16be(((8 + p) << 8) | 3):
            return -1
        return self.__read_u8()

    def Servo(self, ch, angle):
        """
        Servo channel control.

        Supported channel styles:
          1) Numeric channel: 10..15 (mapped to SV10..SV15)
          2) Command byte: SV10..SV15, SV_ALL

        angle:
          MakeCode supports -1..200:
            -1 commonly means "free / detach"
          We clamp to [-1..200] and send as 8-bit (two's complement for -1 -> 255)

        Protocol:
          write UInt16BE value = (servo_cmd << 8) | angle_byte
        """
        cmd_table = {10: SV10, 11: SV11, 12: SV12, 13: SV13, 14: SV14, 15: SV15}
        ch_i = int(ch)

        # Accept both numeric channel (10..15) and command bytes (SV10..SV15/SV_ALL)
        if ch_i in cmd_table:
            cmd = cmd_table[ch_i]
        elif ch_i in (SV10, SV11, SV12, SV13, SV14, SV15, SV_ALL):
            cmd = ch_i
        else:
            return  # invalid channel -> do nothing

        a = self.__clamp(int(angle), -1, 200) & 0xFF
        self.__write_u16be(((int(cmd) & 0xFF) << 8) | a)

    def ADC(self, adc_ch, settle_ms=0):
        """
        ADC read.

        Supported input styles:
          1) ADC(0..7)            : channel index style
          2) ADC(ADC0..ADC7)      : command byte style
          else -> return -1

        settle_ms:
          Optional delay between command write and 16-bit read.
          Some devices need a short conversion time before data is ready.

        Protocol (MakeCode):
          write ADC_CH (UInt8)
          read  UInt16BE

        Implementation detail:
          Some firmwares may accept alternative framing, so we try:
            A) write 1 byte cmd, then read 2 bytes
            B) write 2 bytes (cmd<<8), then read 2 bytes
        """
        if not self.__present():
            return -1

        cmd_table = [ADC0, ADC1, ADC2, ADC3, ADC4, ADC5, ADC6, ADC7]
        x = int(adc_ch)

        # 1) Channel index style
        if 0 <= x <= 7:
            cmd = cmd_table[x]
        # 2) Command byte style
        elif x in cmd_table:
            cmd = x
        # 3) Invalid
        else:
            return -1

        # Method A: write cmd as 1 byte, then read 2 bytes
        if self.__write_u8(cmd, repeat=False):
            if settle_ms > 0:
                sleep(int(settle_ms))
            v = self.__read_u16be(repeat=False)
            if v != -1:
                return v

        # Method B: write cmd in high byte (2 bytes), then read 2 bytes
        if self.__write_u16be((int(cmd) << 8) | 0x00, repeat=False):
            if settle_ms > 0:
                sleep(int(settle_ms))
            return self.__read_u16be(repeat=False)

        return -1

    def Motor(self, direction, speed):
        """
        Motor group control (both motors at the same speed).

        direction:
          FORWARD (0) or BACKWARD (1)
        speed:
          0..100

        Protocol:
          Forward : write (0x23<<8) | speed
          Backward: write (0x23<<8) | (256 - speed)
        """
        spd = self.__clamp(int(speed), 0, 100)
        if int(direction) == FORWARD:
            self.__write_u16be((0x23 << 8) | (spd & 0xFF))
        else:
            self.__write_u16be((0x23 << 8) | ((256 - spd) & 0xFF))

    def Motor2(self, direction, speed1, speed2):
        """
        Motor dual control (M1 and M2 independently).

        direction:
          FORWARD (0) or BACKWARD (1)
        speed1/speed2:
          0..100 for M1 and M2

        Protocol:
          Forward :
            write (0x21<<8) | speed1
            write (0x22<<8) | speed2
          Backward:
            write (0x21<<8) | (256 - speed1)
            write (0x22<<8) | (256 - speed2)
        """
        spd1 = self.__clamp(int(speed1), 0, 100)
        spd2 = self.__clamp(int(speed2), 0, 100)
        if int(direction) == FORWARD:
            self.__write_u16be((0x21 << 8) | (spd1 & 0xFF))
            self.__write_u16be((0x22 << 8) | (spd2 & 0xFF))
        else:
            self.__write_u16be((0x21 << 8) | ((256 - spd1) & 0xFF))
            self.__write_u16be((0x22 << 8) | ((256 - spd2) & 0xFF))

    def Reset(self):
        """
        Reset command (protocol-defined).
        MakeCode writes 0 as a single byte.
        """
        self.__write_u8(0)

    def SetMotor(self, channel, direction, speed):
        """
        Per-channel motor control.

        channel:
          M1, M2, M3, M4, M12, M_ALL (command byte for high byte)
        direction:
          FORWARD or BACKWARD
        speed:
          0..100

        Protocol:
          Forward : write (channel<<8) | speed
          Backward: write (channel<<8) | (256 - speed)
        """
        ch = int(channel) & 0xFF
        spd = self.__clamp(int(speed), 0, 100)
        val = spd if int(direction) == FORWARD else ((256 - spd) & 0xFF)
        self.__write_u16be((ch << 8) | val)

    def Spin(self, spin_dir, speed):
        """
        Spin in place (motors in opposite directions).

        spin_dir:
          SPIN_LEFT or SPIN_RIGHT
        speed:
          0..100

        Protocol:
          Left:
            M1 = speed, M2 = 256 - speed
          Right:
            M2 = speed, M1 = 256 - speed
        """
        spd = self.__clamp(int(speed), 0, 100) & 0xFF
        rev = (256 - spd) & 0xFF
        if int(spin_dir) == SPIN_LEFT:
            self.__write_u16be((0x21 << 8) | spd)
            self.__write_u16be((0x22 << 8) | rev)
        else:
            self.__write_u16be((0x22 << 8) | spd)
            self.__write_u16be((0x21 << 8) | rev)

    def Turn(self, turn_dir, speed):
        """
        Turn (pivot) by stopping one motor and driving the other.

        turn_dir:
          TURN_LEFT or TURN_RIGHT
        speed:
          0..100

        Protocol:
          Left : M2 = speed, M1 = 0
          Right: M1 = speed, M2 = 0
        """
        spd = self.__clamp(int(speed), 0, 100) & 0xFF
        if int(turn_dir) == TURN_LEFT:
            self.__write_u16be((0x22 << 8) | spd)
            self.__write_u16be((0x21 << 8) | 0)
        else:
            self.__write_u16be((0x21 << 8) | spd)
            self.__write_u16be((0x22 << 8) | 0)

    def MotorStop(self, ch):
        """
        Stop motor(s) by writing speed 0 to the chosen channel.

        Accepts:
          - M1/M2/M3/M4/M12/M_ALL command bytes
          - or numeric shortcuts: 1,2,3,4,12

        Protocol:
          write (channel<<8) | 0
        """
        if ch == M1 or ch == 1:
            self.__write_u16be((M1 << 8) | 0)
        if ch == M2 or ch == 2:
            self.__write_u16be((M2 << 8) | 0)
        if ch == M3 or ch == 3:
            self.__write_u16be((M3 << 8) | 0)
        if ch == M4 or ch == 4:
            self.__write_u16be((M4 << 8) | 0)
        if ch == M12 or ch == 12:
            self.__write_u16be((M12 << 8) | 0)
        if ch == M_ALL:
            self.__write_u16be((M_ALL << 8) | 0)

    # ---------------------------
    # Public API (short movement helpers)
    # ---------------------------
    # These are convenience wrappers around Motor/Motor2/Turn/Spin.
    # If t_sec > 0, the robot runs for that duration (seconds).
    # Note: these functions do not auto-stop at the end; call ao() if needed.

    def fd(self, spd, t_sec=0):
        """Move forward at spd (%). Optional duration in seconds."""
        self.Motor(FORWARD, spd)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def fd2(self, spd1, spd2, t_sec=0):
        """Move forward with independent left/right speeds (%). Optional duration in seconds."""
        self.Motor2(FORWARD, spd1, spd2)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def bk(self, spd, t_sec=0):
        """Move backward at spd (%). Optional duration in seconds."""
        self.Motor(BACKWARD, spd)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def bk2(self, spd1, spd2, t_sec=0):
        """Move backward with independent left/right speeds (%). Optional duration in seconds."""
        self.Motor2(BACKWARD, spd1, spd2)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def sl(self, spd, t_sec=0):
        """Spin left (in-place rotation) at spd (%). Optional duration in seconds."""
        self.Spin(SPIN_LEFT, spd)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def sr(self, spd, t_sec=0):
        """Spin right (in-place rotation) at spd (%). Optional duration in seconds."""
        self.Spin(SPIN_RIGHT, spd)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def tl(self, spd, t_sec=0):
        """Turn left (pivot turn) at spd (%). Optional duration in seconds."""
        self.Turn(TURN_LEFT, spd)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def tr(self, spd, t_sec=0):
        """Turn right (pivot turn) at spd (%). Optional duration in seconds."""
        self.Turn(TURN_RIGHT, spd)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    def ao(self, t_sec=0):
        """All stop (stop all motors). Optional wait time in seconds."""
        self.MotorStop(M_ALL)
        if t_sec > 0:
            if self.IsMicroBit:
                sleep(t_sec * 1000)
            else:
                sleep(t_sec)

    # ---------------------------
    # Public API (serial bridge helpers)
    # ---------------------------
    def SerialAvailable(self):
        """
        Query serial RX buffer availability via the board's serial bridge.

        Protocol:
          write 0x0001 (UInt16BE)
          read  UInt8
          return True if > 0, else False
        """
        if not self.__write_u16be(0x0001):
            return False
        r = self.__read_u8()
        return (r > 0)

    def SerialRead(self):
        """
        Read one byte from the board's serial bridge RX buffer.

        Protocol:
          write 0x0002 (UInt16BE)
          read  UInt8
          return byte (0..255), or -1 on error
        """
        if not self.__write_u16be(0x0002):
            return -1
        return self.__read_u8()

    def SetUartBaud(self, baudrate):
        """
        Map baud rate to a small type code used by the serial bridge header (0x04 | type).

        Supported:
          2400   -> type 0
          9600   -> type 1
          57600  -> type 2
          115200 -> type 3

        Any other value defaults to type 0.
        """
        self.UART_BAUD_TYPE = 0
        if baudrate == 2400:
            self.UART_BAUD_TYPE = 0
        elif baudrate == 9600:
            self.UART_BAUD_TYPE = 1
        elif baudrate == 57600:
            self.UART_BAUD_TYPE = 2
        elif baudrate == 115200:
            self.UART_BAUD_TYPE = 3

    # SerialWrite() is currently disabled (commented out).
    # Keep this section as reference if you re-enable it later.
    #
    # def SerialWrite(self, buf, chunk_size=16):
    #     """
    #     Write data to the board's serial bridge via I2C.
    #     buf can be str/bytes/bytearray/list-of-int.
    #
    #     To improve reliability, payload is sent in chunks to avoid I2C buffer issues.
    #     """
    #     payload = self.__to_bytes(buf)
    #     baud = int(self.UART_BAUD_TYPE) & 0xFF
    #     header = bytes([(0x04 | baud) & 0xFF])
    #
    #     # Send header (sets UART baud mode on the bridge)
    #     if not self.__write_buf(header, repeat=False):
    #         return False
    #
    #     # Send payload in chunks
    #     cs = int(chunk_size)
    #     if cs <= 0:
    #         cs = 16
    #
    #     n = len(payload)
    #     i0 = 0
    #     while i0 < n:
    #         part = payload[i0:i0 + cs]
    #         if not self.__write_buf(part, repeat=False):
    #             return False
    #         i0 += cs
    #
    #     return True
