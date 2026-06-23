import zmq
import threading

class ZmqPublisher:
    def __init__(self, bind_addr="tcp://0.0.0.0:8889"):
        self.context = zmq.Context.instance()
        self.socket = self.context.socket(zmq.PUB)
        self.socket.setsockopt(zmq.SNDHWM, 500)
        self.socket.bind(bind_addr)

        # Optional but recommended for thread safety
        self.lock = threading.Lock()

    def send(self, topic: bytes, metadata: bytes, image: bytes):
        # ZMQ sockets are NOT thread-safe → protect with lock
        with self.lock:
            self.socket.send_multipart([topic, metadata, image])