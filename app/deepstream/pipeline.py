from gi.repository import Gst

from deepstream.sources import (
    create_source_bin
)


class DeepStreamPipeline:

    def __init__(
        self,
        cameras,
        probe_callback
    ):
        self.cameras = cameras
        self.probe_callback = probe_callback

    def build(self):

        pipeline = Gst.Pipeline.new(
            "deepstream"
        )

        streammux = Gst.ElementFactory.make(
            "nvstreammux",
            "streammux"
        )

        streammux.set_property(
            "batch-size",
            len(self.cameras)
        )

        streammux.set_property(
            "live-source",
            1
        )

        pipeline.add(streammux)

        for idx, cam in enumerate(
            self.cameras
        ):

            source = create_source_bin(
                idx,
                cam
            )

            pipeline.add(source)

            srcpad = source.get_static_pad(
                "src"
            )

            sinkpad = streammux.request_pad_simple(
                f"sink_{idx}"
            )

            srcpad.link(sinkpad)

        infer = Gst.ElementFactory.make(
            "nvinferserver",
            "primary"
        )

        infer.set_property(
            "config-file-path",
            "/app/config/inferserver.txt"
        )

        pipeline.add(infer)

        streammux.link(infer)

        pad = infer.get_static_pad("src")

        pad.add_probe(
            Gst.PadProbeType.BUFFER,
            self.probe_callback,
            None
        )

        self.pipeline = pipeline

        return pipeline