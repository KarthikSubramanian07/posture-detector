import numpy as np
from flask import Flask, jsonify
from get_depth import get_depth, get_features, load_latest_frame
from posture_rules import find_problems
from flask_cors import CORS
import math

# Labels of the face-parsing model
FACE, NECK, CHEST = 1, 2, 18

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
@app.route('/api/get_metrics', methods=['GET'])
def compute_torsion_id():
    image = load_latest_frame()
    depth_img = get_depth(image)
    face_mask, neck_mask, chest_mask = get_features(image, [FACE, NECK, CHEST])
    metric_dict = {}
    metric_dict["chest_roll"], metric_dict["chest_pitch"] = compute_rolls(depth_img, chest_mask)
    metric_dict["neck_roll"], metric_dict["neck_pitch"] = compute_rolls(depth_img, neck_mask)
    metric_dict["face_roll"], metric_dict["face_pitch"] = compute_rolls(depth_img, face_mask)
    metric_dict["face_dist"] = compute_avg_dist(depth_img, face_mask)
    metric_dict["chest_dist"] = compute_avg_dist(depth_img, chest_mask)
    metric_dict["depth_diff"] = None
    if metric_dict["chest_dist"] is not None and metric_dict["face_dist"] is not None:
        metric_dict["depth_diff"] = metric_dict["chest_dist"] - metric_dict["face_dist"]
    metric_dict["neck_area"] = compute_area(neck_mask)
    metric_dict["eye_strain"] = None
    if metric_dict["face_dist"] is not None:
        metric_dict["eye_strain"] = get_eye_strain(metric_dict["face_dist"])
    metric_dict["neck_strain"] = None
    if metric_dict["face_pitch"] is not None and metric_dict["neck_pitch"] is not None:
        metric_dict["neck_strain"] = get_neck_strain(metric_dict["face_pitch"], metric_dict["neck_area"])
    # Without a face there is nobody to judge: neither good nor bad.
    metric_dict["posture"] = None
    if metric_dict["face_dist"] is not None:
        metric_dict["posture"] = int(is_correct(metric_dict))
    return jsonify(metric_dict)

def compute_rolls(depth_img, depth_mask):
    """Return (roll, pitch) in degrees, or (None, None) if the body part is not visible."""
    y, x = np.nonzero(depth_mask)
    if len(x) < 3: # a plane needs three points
        return None, None
    z = depth_img[y,x]
    x = x.astype(np.float64)
    y = y.astype(np.float64)
    z = z.astype(np.float64)
    x = x - x.mean()
    y = y - y.mean()
    pts = np.stack((x, y, z), axis = 1)
    centered = pts - pts.mean(axis = 0)
    cov = np.cov(centered, rowvar=False)
    eigvals, eigvecs = np.linalg.eigh(cov)
    normal = eigvecs[:, np.argmin(eigvals)]
    normal /= np.linalg.norm(normal)

    nx, ny, nz = normal
    pitch = np.arctan2(ny, nz)*(180/math.pi)
    roll  = np.arctan2(nx, nz)*(180/math.pi)
    pitch = min(abs(pitch), abs(pitch+180), abs(pitch-180))
    roll = min(abs(roll), abs(roll+180), abs(roll-180))
    return roll, pitch

def compute_avg_dist(depth_img, depth_mask):
    """Return the average depth, or None if the body part is not visible."""
    if not depth_mask.any():
        return None
    return depth_img[depth_mask].mean()

def compute_area(depth_mask):
    return int(np.count_nonzero(depth_mask))

def get_neck_strain(face_pitch, neck_area):
    ans = max(0, 2*face_pitch - neck_area/2000)
    return ans

def get_eye_strain(face_depth):
    ans = 40/(face_depth/5)
    return ans
def is_correct(metric_dict):
    return not find_problems(metric_dict)

@app.after_request
def handle_options(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Requested-With"

    return response
# Run
if __name__ == '__main__':
    app.run(host="0.0.0.0",port=5500, debug=True)
