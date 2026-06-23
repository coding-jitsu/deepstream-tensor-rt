#!/bin/bas

docker run --rm -it --gpus all nvcr.io/nvidia/deepstream:8.0-samples-multiarch python -c "
import onnx
m=onnx.load('model.onnx')
print([i.name for i in m.graph.input])
print([o.name for o in m.graph.output])
"