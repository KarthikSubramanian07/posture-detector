import os
import sys
from pathlib import Path

# Set environment variables BEFORE any imports
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

# Import torch FIRST before transformers
import torch
from torch import nn
import numpy as np
from PIL import Image

# CRITICAL FIX for PyTorch 2.9.0+: Patch torch.load BEFORE importing transformers
# This prevents the "Cannot copy out of meta tensor" error
_original_torch_load = torch.load

def _patched_torch_load(*args, **kwargs):
    # Force weights_only=False to prevent meta tensor issues
    if 'weights_only' not in kwargs:
        kwargs['weights_only'] = False
    return _original_torch_load(*args, **kwargs)

torch.load = _patched_torch_load

print("✓ PyTorch patches applied")
print(f"✓ PyTorch version: {torch.__version__}")

# NOW import transformers AFTER all patches are applied
from transformers import pipeline, SegformerImageProcessor, SegformerForSemanticSegmentation

print(torch.__version__)
print(torch.backends.mps.is_available())
print(torch.backends.mps.is_built())

SESSIONS_DIR = Path(__file__).resolve().parent.parent / "storage" / "sessions"

# Global model cache to prevent reloading and meta tensor issues
_depth_pipe = None
_face_parsing_model = None
_face_parsing_processor = None

def load_latest_frame():
    session_dir = get_most_recent_dir(SESSIONS_DIR)
    frame = get_most_recent_file(os.path.join(session_dir, "frames")) if session_dir else None
    if frame is None:
        raise FileNotFoundError(f"No webcam frame found in {SESSIONS_DIR}")
    return Image.open(frame)

def get_depth(image):
    """Return the depth of each pixel, 0 to 255, as an H x W array."""
    global _depth_pipe

    if _depth_pipe is None:
        if (torch.cuda.is_available()):
            device = "cuda"
        elif (torch.backends.mps.is_available()):
            device = "mps"
        else:
            device = "cpu"
        _depth_pipe = pipeline(task="depth-estimation", model="depth-anything/Depth-Anything-V2-Metric-Indoor-Base-hf", use_fast=True, device = device)
    return np.array(_depth_pipe(image)["depth"])

def get_features(image, features):
    """Return one H x W boolean mask per requested face-parsing label."""
    global _face_parsing_model, _face_parsing_processor

    device = torch.device("cpu")  # Force CPU to avoid device issues

    # Use cached model if available to avoid reloading issues
    if _face_parsing_model is None or _face_parsing_processor is None:
        print("Loading face parsing model for the first time...")

        _face_parsing_processor = SegformerImageProcessor.from_pretrained("jonathandinu/face-parsing")

        # Load model with transformers 4.45 - should work cleanly
        print("Loading face parsing model...")
        _face_parsing_model = SegformerForSemanticSegmentation.from_pretrained(
            "jonathandinu/face-parsing",
            torch_dtype=torch.float32
        )

        # Move to device and set to eval mode
        _face_parsing_model = _face_parsing_model.to(device)
        _face_parsing_model.eval()
        print(f"✓ Model loaded successfully on {device}")
    else:
        print("Using cached face parsing model")

    model = _face_parsing_model
    image_processor = _face_parsing_processor

    # run inference on image
    inputs = image_processor(images=image, return_tensors="pt").to(device)
    with torch.no_grad():
        outputs = model(**inputs)
    logits = outputs.logits 

    # resize output to match input image dimensions
    upsampled_logits = nn.functional.interpolate(logits,
                    size=image.size[::-1], # H x W
                    mode='bilinear',
                    align_corners=False)

    # get label masks
    labels = upsampled_logits.argmax(dim=1)[0]

    # Debug: Check what labels we're getting
    unique_labels = torch.unique(labels)
    print(f"Unique labels found in image: {unique_labels.tolist()}")

    labels = labels.cpu().numpy()
    return [labels == feature for feature in features]

def get_most_recent_file(directory_path):

    if not os.path.isdir(directory_path):
        print(f"Error: Directory '{directory_path}' not found.")
        return None
    files = [os.path.join(directory_path, f) for f in os.listdir(directory_path) if os.path.isfile(os.path.join(directory_path, f))]
    if not files:
        print(f"No files found in directory '{directory_path}'.")
        return None

    most_recent_file = max(files, key=os.path.getmtime)
    return most_recent_file

def get_most_recent_dir(directory_path):

    if not os.path.isdir(directory_path):
        print(f"Error: Directory '{directory_path}' not found.")
        return None
    dirs = [os.path.join(directory_path, f) for f in os.listdir(directory_path) if os.path.isdir(os.path.join(directory_path, f))]
    if not dirs:
        print(f"No files found in directory '{directory_path}'.")
        return None

    most_recent_dir = max(dirs, key=os.path.getmtime)
    return most_recent_dir

