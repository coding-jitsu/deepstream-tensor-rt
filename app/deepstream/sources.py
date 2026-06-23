from gi.repository import Gst


def create_source_bin(
    index,
    camera
):

    source = Gst.ElementFactory.make(
        "nvurisrcbin",
        f"source-{index}"
    )

    source.set_property(
        "uri",
        camera.uri
    )

    source.set_property(
        "rtsp-reconnect-interval",
        10
    )

    source.set_property(
        "rtsp-reconnect-attempts",
        -1
    )

    source.set_property(
        "latency",
        200
    )

    return source