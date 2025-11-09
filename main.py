from machine import Pin, PWM
from utime import sleep
from network_config import SSID
from network_config import PASSWORD
from gpio_lcd import GpioLcd
from time import sleep
from sys import byteorder
import network
import socket
import _thread

FREQUENCY = 100
MAX_SPEED = 65_000
TURN_SPEED = 15_000
W_PRESSED = 1
S_PRESSED = 2
A_PRESSED = 4
D_PRESSED = 8
G_PRESSED = 16
F_PRESSED = 32

client_loop = True
main_loop = True


class ShutdownException(Exception):
    def __init__(self):
        super().__init__()


def cleanup():
    print("sprzatam")
    front_left_velocity.duty_u16(0)
    front_right_velocity.duty_u16(0)
    rear_left_velocity.duty_u16(0)
    rear_right_velocity.duty_u16(0)
    front_left_velocity.deinit()
    front_right_velocity.deinit()
    rear_left_velocity.deinit()
    rear_right_velocity.deinit()
    front_left_direction.Off()
    rear_left_direction.Off()
    front_right_direction.Off()
    rear_right_direction.Off()
    client_socket.close()
    main_socket.close()
    wlan.disconnect()
    wlan.active(False)
    display.clear()
    display.putstr("Zakonczylem")
    print("posprzatalem")
    control_led.value(0)


def managment_thread():
    global client_loop
    reset_button = Pin(21, Pin.IN)
    shutdown_button = Pin(20, Pin.IN)
    while True:
        sleep(0.1)
        if reset_button.value() == 1:
            client_loop = False
            print("Koniec klienta")

        if shutdown_button.value() == 1:
            print("Koniec maina")
            main_loop = False


class DirectionManager:
    def __init__(self, pin1, pin2):
        self.pin1 = Pin(pin1, Pin.OUT)
        self.pin2 = Pin(pin2, Pin.OUT)
        self.pin1.toggle()

    def ChangeDirection(self):
        self.pin1.toggle()
        self.pin2.toggle()

    def DirectionForward(self):
        self.pin1.value(1)
        self.pin2.value(0)

    def DirectionBackwards(self):
        self.pin1.value(0)
        self.pin2.value(1)

    def Off(self):
        self.pin1.value(0)
        self.pin2.value(0)


_thread.start_new_thread(managment_thread, ())
control_led = Pin(22, Pin.OUT)
while main_loop:
    client_loop = True
    left_velocity = PWM(Pin(15, Pin.OUT), freq=FREQUENCY)
    left_direction = DirectionManager(13, 14)
    right_velocity = PWM(Pin(16, Pin.OUT), freq=FREQUENCY)
    right_direction = DirectionManager(17, 18)

    display = GpioLcd(
        rs_pin=Pin(0),
        enable_pin=Pin(1),
        d4_pin=Pin(2),
        d5_pin=Pin(3),
        d6_pin=Pin(4),
        d7_pin=Pin(5),
        num_lines=2,
        num_columns=16,
    )

    display.clear()
    wlan = network.WLAN(network.STA_IF)
    try:
        display.clear()
        display.putstr("Czekam na polaczenie z siecia")
        print("Czekam na polaczenie z siecia")
        wlan.active(True)
        wlan.connect(SSID, PASSWORD)
        max_wait = 10
        while max_wait > 0:
            control_led.value(1)
            sleep(0.5)
            if wlan.status() < 0 or wlan.status() >= 3:
                break
            max_wait -= 1
            control_led.value(0)
            sleep(0.5)

        display.clear()
        if wlan.status() != 3:
            display.putstr("Nie udalo sie   polaczyc")
            display.putstr(str(wlan.status()))
            control_led.value(0)
        else:
            status = wlan.ifconfig()
            control_led.value(1)
            print(status[0])
            print(wlan.ifconfig())
            print("kod:" + status[0].split(".")[-1])
            display.putstr("kod:" + status[0].split(".")[-1])

        addr = socket.getaddrinfo("0.0.0.0", 50103)[0][-1]
        main_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        main_socket.bind(addr)
        main_socket.listen()
        client_socket, client_addr = main_socket.accept()
        print("client: ", client_addr)
        display.clear()
        display.putstr("Polaczono z klientem")
        while client_loop:
            data = client_socket.recv(8)
            data_transformed = int.from_bytes(data, "big")
            if data_transformed & W_PRESSED == W_PRESSED:
                left_direction.DirectionForward()
                right_direction.DirectionForward()

                left_velocity.duty_u16(MAX_SPEED)
                right_velocity.duty_u16(MAX_SPEED)

            if data_transformed & S_PRESSED == S_PRESSED:
                left_direction.DirectionBackwards()
                right_direction.DirectionBackwards()

                left_velocity.duty_u16(MAX_SPEED)
                right_velocity.duty_u16(MAX_SPEED)

            if data_transformed & A_PRESSED == A_PRESSED:
                left_velocity.duty_u16(0)
                right_velocity.duty_u16(MAX_SPEED)

            if data_transformed & D_PRESSED == D_PRESSED:
                left_velocity.duty_u16(MAX_SPEED)
                right_velocity.duty_u16(0)

            if data_transformed & G_PRESSED == G_PRESSED:
                left_direction.DirectionForward()
                right_direction.DirectionBackwards()

                left_velocity.duty_u16(MAX_SPEED)
                right_velocity.duty_u16(MAX_SPEED)

            if data_transformed & F_PRESSED == F_PRESSED:
                left_direction.DirectionBackwards()
                right_direction.DirectionForward()

                left_velocity.duty_u16(MAX_SPEED)
                right_velocity.duty_u16(MAX_SPEED)

            if data_transformed == 0:
                left_direction.DirectionForward()
                right_direction.DirectionForward()
                left_velocity.duty_u16(0)
                right_velocity.duty_u16(0)


            print(data_transformed)

    except KeyboardInterrupt:
        cleanup()

    cleanup()

cleanup()
