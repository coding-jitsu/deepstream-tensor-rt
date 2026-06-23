from datetime import datetime

import pyds


def create_probe(
    publisher,
    source_map
):

    def probe(
        pad,
        info,
        user_data
    ):

        gst_buffer = info.get_buffer()

        batch_meta = (
            pyds.gst_buffer_get_nvds_batch_meta(
                hash(gst_buffer)
            )
        )

        l_frame = (
            batch_meta.frame_meta_list
        )

        while l_frame:

            frame_meta = (
                pyds.NvDsFrameMeta.cast(
                    l_frame.data
                )
            )

            source_id = (
                frame_meta.pad_index
            )

            camera = source_map[
                source_id
            ]

            detections = []

            l_obj = (
                frame_meta.obj_meta_list
            )

            while l_obj:

                obj = (
                    pyds.NvDsObjectMeta.cast(
                        l_obj.data
                    )
                )

                detections.append({
                    "class_id":
                        obj.class_id,

                    "label":
                        obj.obj_label,

                    "confidence":
                        obj.confidence,

                    "bbox": [
                        obj.rect_params.left,
                        obj.rect_params.top,
                        obj.rect_params.width,
                        obj.rect_params.height
                    ]
                })

                l_obj = l_obj.next

            # JPEG extraction omitted for brevity.
            # Use NvBufSurface -> numpy conversion.

            l_frame = l_frame.next

        return Gst.PadProbeReturn.OK

    return probe