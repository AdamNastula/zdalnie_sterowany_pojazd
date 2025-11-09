import socket
import threading
from time import monotonic_ns, sleep

import customtkinter as tk
import speech_recognition as sr
from ollama import ChatResponse, chat


class Main_Window(tk.CTk):
    """Glowna klasa aplikacji.
    Zawiera w sobie glowny widok oraz implementacje podstawowych funkcjonalnosci"""

    def __init__(self):
        super().__init__()
        self.geometry("300x300")
        self.code_label = tk.CTkLabel(self, text="Podaj kod z wyswietlacza auta.")
        self.code_entry = tk.CTkEntry(self, placeholder_text="Kod...")
        self.code_submit_button = tk.CTkButton(
            self, text="Wyslij", command=self.code_submit
        )
        self.success_label = tk.CTkLabel(self, text="Nawiazano polaczenie!")
        self.record_button = tk.CTkButton(
            self, text="Nagraj polecenie", command=self.record
        )
        self.record_label = tk.CTkLabel(self, text="Czekam na polecenie!")
        self.text = tk.CTkLabel(self)
        self.pressed_keys = {x: False for x in ["a", "d", "w", "s", "g", "f"]}
        self.code_label.pack()
        self.code_entry.pack()
        self.code_submit_button.pack()
        self.sending_thread = threading.Thread(
            target=self.sending_thread_function, daemon=True
        )
        self.bind("<KeyPress>", self.on_key_press)
        self.bind("<KeyRelease>", self.on_key_release)
        self.main_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    def code_submit(self):
        """Funkcja laczy sie z samochodem poprzez socket.
        Uzytkownik podaje kod wyswietlony na samochodzie celem polaczenia.
        """
        try:
            user_input = self.code_entry.get()
            int(user_input)
            ai = socket.getaddrinfo("192.168.0." + user_input, 50103)
            addr = ai[0][-1]
            self.code_label.configure(text=addr)
            self.main_socket.connect(addr)
            self.code_label.destroy()
            self.code_entry.destroy()
            self.code_submit_button.destroy()
            self.success_label.pack()
            self.record_button.pack()
            self.record_label.pack()
            self.sending_thread.start()
        except ValueError:
            print("BLAD")
            self.code_label.configure(text="Nalezy podac poprawna liczbe.")
        except Exception as e:
            self.code_label.configure(text=e)

    def on_key_press(self, event):
        """Funkcja zczytujaca klikniecie w klawisz"""
        self.pressed_keys[event.char] = True

    def on_key_release(self, event):
        """Funkcja zczytujaca 'release' przycisku klawiatury"""
        self.pressed_keys[event.char] = False

    def drive(self, meters, direction):
        """Funkcja sluzaca do wydania polecenia przejechania 'meters' metrow w danym kierunku
        Funkcja oparta jest o zmierzony czas w ktorym samochod przejezdza jeden metr
        """
        start_time = monotonic_ns()
        self.pressed_keys[direction] = True
        while True:
            sleep(0.1)
            time = monotonic_ns() - start_time
            if time >= meters * 1_750_000_000:
                break

        self.pressed_keys[direction] = False

    def rotate(self):
        """Funkcja sluzaca do realizacji polecenia zawrocenia, rowniez oparta o zmierzony czas"""
        start_time = monotonic_ns()
        self.pressed_keys["g"] = True
        while True:
            sleep(0.1)
            time = monotonic_ns() - start_time
            if time >= 750_000_000:
                break

        self.pressed_keys["g"] = False

    def turn(self, side):
        """Skrecenie w dana strone - oparte o czas"""
        start_time = monotonic_ns()
        self.pressed_keys[side] = True
        while True:
            sleep(0.1)
            time = monotonic_ns() - start_time
            if time >= 750_000_000:
                break

        self.pressed_keys[side] = False

    def record(self):
        """Funkcja przeksztalca podana wraze w polecenie zrozumiale dla samochodu"""
        self.record_button.configure(state=tk.DISABLED)
        recognizer = sr.Recognizer()
        try:
            # pobranie komendy glosowej i przepuszczenie jej przez model voice to text
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.2)
                audio = recognizer.listen(source)
                command = recognizer.recognize_google(audio, language="pl")

                # jesli udalo sie przeksztalcic komende to normalizujemy ja przy pomocy LLM'a
                if command:
                    # prompt do modelu llama3.2
                    content = (
                        """Na podstawie podanego zdania wybierz odpowiedz sposrod podanych co ma zrobic kierowca auta. Zdanie: \n"""
                        + command
                        + """.\n\nPodane odpowiedzi:\n     1: Jechać do przodu\n     2: Jechać do tyłu\n     3: Skręcić w lewo\n     4: Skręcić w prawo\n     5: Zawrócić\nUdziel odpowiedzi poprzez podanie tylko i wyłacznie odpowiedniego NUMERU odpowiedzi. Wszelkie inne informacje są traktowane jako błąd. Wez gleboki oddech. Powodzenia!"""
                    )
                    response: ChatResponse = chat(
                        model="llama3.2",
                        messages=[
                            {
                                "role": "user",
                                "content": content,
                            },
                        ],
                    )
                    normalized_command = response.message.content.strip()
                    normalized_command = normalized_command.replace(".", "")
                    copy = normalized_command
                    normalized_command = ""
                    for letter in copy:
                        if letter in ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"]:
                            normalized_command += letter

                    print(command + "\n" + normalized_command)
                    if normalized_command == "1":
                        # osobne zapytanie do LLM'a o to ile metrow ma przejechac samochod
                        content = (
                            """Na podstawie podanego zdania odpowiedz ILE metrow ma przejechac kierowca auta. Zdanie:\n"""
                            + command
                            + """.\n\n Na podstawie tego zdania powiedz ile metrów ma przejechać samochód?. Odpowiedz tylko i wyłącznie pojedynczą liczbą zapisaną dziesiętnie bez kropki. Wez głęboki oddech. Powodzenia!"""
                        )
                        response: ChatResponse = chat(
                            model="llama3.2",
                            messages=[
                                {
                                    "role": "user",
                                    "content": content,
                                },
                            ],
                        )
                        meters = response.message.content
                        meters = meters.replace(".", "")
                        copy = meters
                        meters = ""
                        for letter in copy:
                            if letter in [
                                "0",
                                "1",
                                "2",
                                "3",
                                "4",
                                "5",
                                "6",
                                "7",
                                "8",
                                "9",
                            ]:
                                meters += letter

                        print("metry:" + meters)
                        try:
                            int_meters = int(meters)
                            if int_meters == 0:
                                int_meters = 1

                            self.drive(int_meters, "w")
                        except ValueError:
                            int_meters = 1
                            self.drive(int_meters, "w")

                    elif normalized_command == "2":
                        content = (
                            """Na podstawie podanego zdania odpowiedz ILE metrow ma przejechac kierowca auta. Zdanie:\n"""
                            + command
                            + """.\n\n Na podstawie tego zdania powiedz ile metrów ma przejechać kierowca samochodu?. Odpowiedz tylko i wyłącznie pojedynczą liczbą zapisaną dziesiętnie bez kropki. Wez głęboki oddech. Powodzenia!"""
                        )
                        response: ChatResponse = chat(
                            model="llama3.2",
                            messages=[
                                {
                                    "role": "user",
                                    "content": content,
                                },
                            ],
                        )
                        meters = response.message.content
                        meters = meters.replace(".", "")
                        copy = meters
                        meters = ""
                        for letter in copy:
                            if letter in [
                                "0",
                                "1",
                                "2",
                                "3",
                                "4",
                                "5",
                                "6",
                                "7",
                                "8",
                                "9",
                            ]:
                                meters += letter

                        print("metry:" + meters)
                        try:
                            int_meters = int(meters)
                            if int_meters == 0:
                                int_meters = 1

                            self.drive(int_meters, "s")
                        except ValueError:
                            int_meters = 1
                            self.drive(int_meters, "s")

                    elif normalized_command == "3":
                        self.turn("a")

                    elif normalized_command == "4":
                        self.turn("d")

                    elif normalized_command == "5":
                        self.rotate()
        except sr.RequestError:
            print("Could not request results from Google Speech Recognition API.")
        except sr.UnknownValueError:
            print("Could not understand audio")
        self.record_button.configure(state=tk.NORMAL)

    def sending_thread_function(self):
        """Funkcja ktora komunikuje sie z samochodem"""
        W_PRESSED = 1
        S_PRESSED = 2
        A_PRESSED = 4
        D_PRESSED = 8
        G_PRESSED = 16
        F_PRESSED = 32
        # sprawdzamy ktore klawisze sa wcisniete i zapalamy odpowiednie bity
        while True:
            data_to_send = 0
            if self.pressed_keys["w"]:
                data_to_send |= W_PRESSED

            if self.pressed_keys["s"]:
                data_to_send |= S_PRESSED

            if self.pressed_keys["a"]:
                data_to_send |= A_PRESSED

            if self.pressed_keys["d"]:
                data_to_send |= D_PRESSED

            if self.pressed_keys["g"]:
                data_to_send |= G_PRESSED

            if self.pressed_keys["f"]:
                data_to_send |= F_PRESSED

            self.main_socket.sendall(data_to_send.to_bytes(8, byteorder="big"))
            sleep(0.1)


Main_Window().mainloop()
