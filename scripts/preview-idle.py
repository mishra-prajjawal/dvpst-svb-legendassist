"""Exit after the preview gateway has accepted no HTTP requests for the idle window."""
import socket
import sys
import time


def requests(socket_path: str) -> int:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(2)
        connection.connect(socket_path)
        connection.sendall(b"GET / HTTP/1.0\r\n\r\n")
        with connection.makefile("rb") as response:
            status = response.readline().split()
            if status[:2] != [b"HTTP/1.1", b"200"]:
                raise RuntimeError("Preview activity endpoint failed")
            _, _, body = response.read(4096).partition(b"\r\n\r\n")
    return int(body.splitlines()[2].split()[2])


def wait_until_idle(socket_path: str, seconds: int) -> None:
    last_count = requests(socket_path)
    deadline = time.monotonic() + seconds
    while True:
        time.sleep(max(0, min(5, deadline - time.monotonic())))
        count = requests(socket_path)
        now = time.monotonic()
        # The private status probe itself adds one request.
        if count != last_count + 1:
            deadline = now + seconds
        elif now >= deadline:
            return
        last_count = count


if __name__ == "__main__":
    wait_until_idle(sys.argv[1], int(sys.argv[2]))
