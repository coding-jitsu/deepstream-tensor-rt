import os
import time
import logging
from functools import wraps
import threading
import redis
from lib.zeromq_publisher import ZmqPublisher
from flask import Flask, jsonify
import ssl
import socket
import queue


from gi.repository import Gst
from gi.repository import GLib


from deepstream.pipeline import (
    DeepStreamPipeline
)

from deepstream.probes import (
    create_probe
)

from app_config_processor import AppConfig
from camera_config_processor import CameraConfig



Gst.init(None)

worker_id = os.getenv(
    "WORKER_ID",
    "worker-0"
)

app = Flask(__name__)


logger = logging.getLogger(__name__)

logging.getLogger("werkzeug").disabled = True

redis_client = None
cache_lock = threading.Lock()
pattern_prefix = "vs:camera_lock:"

def try_lock_camera(redis_client, branch_code, branch_ip, camera_id):
    print("trying to lock a camera")
    lock_key = f"{pattern_prefix}{branch_code}:{branch_ip}:{camera_id}"
    lock = redis_client.lock(lock_key)#, timeout=timeout)
    pod_ip = os.getenv("POD_IP") or socket.gethostbyname(socket.gethostname())

    acquired = lock.acquire(blocking=False)
    if acquired:
        redis_client.set(lock_key, pod_ip)
        logger.info(f"[LOCK ACQUIRED] Camera {branch_code}-{branch_ip}-{camera_id}")
        return lock  # Return the lock object so caller can release later
    else:
        # Lock not acquired
        return None



def generate_camera_frame_queue_dictionary(cameraConfig:list):
    camera_dict = {}
    for config in cameraConfig:
        for camera in config['cameras']:
            camera_dict[f"{config['branch_code']}-{config['ip']}-{camera['camera_id']}"] = queue.Queue(maxsize=10)

    return camera_dict


def start_processor(redis_client, config, cameraConfig:list, name):
    idx = 0
    threads = []
    while True and len(cameraConfig) and len(threads) < (config.numberOfCameraConnections or 1):
        stream = cameraConfig[idx]
        branch_code = stream["branch_code"]
        branch_ip = stream["ip"]
        monb_host = stream["monb_host"]
        cameras = stream["cameras"]

        for camera in cameras:

            camera_id = camera["camera_id"]

            lock = try_lock_camera(
                redis_client,
                branch_code,
                branch_ip,
                camera_id
            )

            if not lock:
                print(f"Camera {branch_code}-{branch_ip}-{camera_id} locked")
                time.sleep(3)
                continue

            print("Add camera to the list")

            if len(threads) < (config.numberOfCameraConnections or 1):
                time.sleep(3)
                continue
            else:
                break

        idx += 1
        if idx >= len(cameraConfig):
            idx = 0  # Wrap around to first camera
        
        time.sleep(3)  # Optional small wait to avoid busy loop

    
@app.route("/cameras")
def get_cameras():
    cursor = 0
    keys = []

    # SCAN instead of KEYS
    while True:
        cursor, batch = redis_client.scan(cursor=cursor, match=f"{pattern_prefix}*", count=100)
        keys.extend(batch)
        if cursor == 0:
            break

    cameras = {}
    for key in keys:
        # Keys may be bytes or string
        key_str = key.decode() if isinstance(key, bytes) else key

        pod_ip = redis_client.get(key)
        # Values may also be bytes or string
        if pod_ip:
            pod_ip_str = pod_ip.decode() if isinstance(pod_ip, bytes) else pod_ip
            cameras[key_str] = pod_ip_str

    return jsonify(cameras)


@app.route("/ping")
def ping():
    return "", 200



if __name__ == "__main__":    
    env = (os.environ.get('SOLUTION_ENV') or 'local').lower()
    
    # Load once at startup
    config = AppConfig.load()
    camera_config = CameraConfig.load()

    # Configure root logger
    logging.basicConfig(
        level=logging.DEBUG if config.useDebugLogging else logging.INFO,  # minimum level to capture
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    redis_client = redis.Redis(
        host=config.redis["host"],
        port=config.redis["port"],
        username=config.redis.get("username", 'default'),
        password=config.redis["password"],
        decode_responses=False,  # Keep as bytes to handle binary embedding data
        ssl=config.redis.get("useSSL", False),  # Enable TLS
        ssl_cert_reqs= ssl.CERT_REQUIRED if config.redis.get("verifySSL", False) else ssl.CERT_NONE
    )

    publisher = ZmqPublisher()
    cameras = []
    source_map = {
    }
    
    thread = threading.Thread(target=start_processor, args=(publisher, redis_client, config, camera_config.data, f"main-processor"))
    thread.start()

    # Start Flask in background thread
    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=8080, debug=False, use_reloader=False),
        daemon=True
    ).start()
    

    probe = create_probe(
        publisher,
        source_map
    )

    pipeline = DeepStreamPipeline(
        cameras,
        probe
    )

    gst_pipeline = pipeline.build()

    gst_pipeline.set_state(
        Gst.State.PLAYING
    )

    loop = GLib.MainLoop()

    loop.run()