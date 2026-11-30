import base64
import io
import socket
import struct
import threading
import time
import mss
import pyautogui
from PIL import Image

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0


def get_local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


class PCMirrorServer:
    """Streams Windows screen to OmniMirror Android app and executes touch/keyboard control."""

    def __init__(self, video_port=6000, ctrl_port=6001, max_width=1280, quality=65, fps=25):
        self.video_port = video_port
        self.ctrl_port = ctrl_port
        self.max_width = max_width
        self.quality = quality
        self.frame_delay = 1.0 / max(1, fps)
        self.running = False
        self._sockets = []

    def start(self):
        if self.running:
            return
        self.running = True
        threading.Thread(target=self._video_server_loop, daemon=True).start()
        threading.Thread(target=self._control_server_loop, daemon=True).start()
        print(f"[PC Mirror] Running on IP: {get_local_ip()} (Video:{self.video_port}, Control:{self.ctrl_port})")

    def stop(self):
        self.running = False
        for sock in self._sockets:
            try:
                sock.close()
            except Exception:
                pass
        self._sockets.clear()
        print("[PC Mirror] Stopped.")

    def _video_server_loop(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", self.video_port))
        srv.listen(2)
        self._sockets.append(srv)

        while self.running:
            try:
                client, addr = srv.accept()
                print(f"[PC Mirror] Phone video connected: {addr[0]}")
                threading.Thread(target=self._stream_to_client, args=(client,), daemon=True).start()
            except Exception:
                if not self.running:
                    break

    def _stream_to_client(self, client: socket.socket):
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            with mss.mss() as sct:
                monitor = sct.monitors[1]  # Primary display
                pc_w, pc_h = monitor["width"], monitor["height"]
                client.sendall(struct.pack("!II", pc_w, pc_h))

                while self.running:
                    t0 = time.perf_counter()
                    raw = sct.grab(monitor)
                    img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

                    if img.width > self.max_width:
                        scale = self.max_width / img.width
                        img = img.resize((self.max_width, int(img.height * scale)), Image.BILINEAR)

                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=self.quality, optimize=False)
                    data = buf.getvalue()

                    client.sendall(struct.pack("!I", len(data)) + data)

                    elapsed = time.perf_counter() - t0
                    if elapsed < self.frame_delay:
                        time.sleep(self.frame_delay - elapsed)
        except Exception:
            pass
        finally:
            try:
                client.close()
            except Exception:
                pass
            print("[PC Mirror] Phone video disconnected.")

    def _control_server_loop(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", self.ctrl_port))
        srv.listen(2)
        self._sockets.append(srv)

        while self.running:
            try:
                client, addr = srv.accept()
                print(f"[PC Mirror] Phone control connected: {addr[0]}")
                threading.Thread(target=self._handle_control_client, args=(client,), daemon=True).start()
            except Exception:
                if not self.running:
                    break

    def _handle_control_client(self, client: socket.socket):
        pc_w, pc_h = pyautogui.size()
        try:
            f = client.makefile("r", encoding="utf-8", errors="ignore")
            for line in f:
                if not self.running:
                    break
                self._execute_command(line.strip(), pc_w, pc_h)
        except Exception:
            pass
        finally:
            try:
                client.close()
            except Exception:
                pass

    def _execute_command(self, cmd: str, pc_w: int, pc_h: int):
        if not cmd:
            return
        parts = cmd.split(" ", 2)
        op = parts[0]

        try:
            if op == "MOVE_REL" and len(parts) == 3:
                pyautogui.moveRel(int(float(parts[1])), int(float(parts[2])), _pause=False)
            elif op == "MOVE_ABS" and len(parts) == 3:
                x = max(0, min(pc_w - 1, int(float(parts[1]) * pc_w)))
                y = max(0, min(pc_h - 1, int(float(parts[2]) * pc_h)))
                pyautogui.moveTo(x, y, _pause=False)
            elif op == "CLICK" and len(parts) >= 2:
                btn = parts[1]
                if btn == "double":
                    pyautogui.doubleClick(_pause=False)
                elif btn in ("left", "right", "middle"):
                    pyautogui.click(button=btn, _pause=False)
            elif op == "DOWN" and len(parts) >= 2:
                pyautogui.mouseDown(button=parts[1], _pause=False)
            elif op == "UP" and len(parts) >= 2:
                pyautogui.mouseUp(button=parts[1], _pause=False)
            elif op == "SCROLL" and len(parts) >= 2:
                pyautogui.scroll(int(float(parts[1])), _pause=False)
            elif op == "TEXT" and len(parts) >= 2:
                text = base64.b64decode(parts[1]).decode("utf-8", errors="ignore")
                if text:
                    pyautogui.write(text, interval=0)
            elif op == "KEY" and len(parts) >= 2:
                key = parts[1].lower()
                if "+" in key:
                    pyautogui.hotkey(*key.split("+"))
                else:
                    pyautogui.press(key)
        except Exception as e:
            print(f"[Control Error] {cmd} -> {e}")


if __name__ == "__main__":
    server = PCMirrorServer()
    server.start()
    print("Enter the IP above inside OmniMirror -> 'View & Control PC from Phone'.")
    print("Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.stop()