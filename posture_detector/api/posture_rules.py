"""The limits that decide whether a reading is bad posture, and the advice for each."""

# A metric is None when the body part it needs is out of the picture.
LIMITS = {
    "eye_strain": 5,
    "neck_strain": 5,
    "chest_roll": 10,
    "chest_pitch": 10,
}

ADVICE = {
    "eye_strain": "Your face is very close to the screen. Sit back a little.",
    "neck_strain": "Your head is tilted. Bring it back in line with your shoulders.",
    "chest_roll": "Your torso is turned to one side. Turn to face your screen.",
    "chest_pitch": "Your torso is not upright. Sit up straight against your chair.",
}


def find_problems(metrics):
    """Return the names of the metrics over their limit, worst first."""
    over = {}
    for name, limit in LIMITS.items():
        value = metrics.get(name)
        if value is not None and value > limit:
            over[name] = value / limit
    return sorted(over, key=over.get, reverse=True)


def build_prompt(metrics):
    """Describe a reading for the AI coach."""
    lines = []
    for name, limit in LIMITS.items():
        value = metrics.get(name)
        reading = "not visible" if value is None else f"{value:.1f}"
        lines.append(f"- {name}: {reading} (good: {limit} or less)")
    problems = ", ".join(find_problems(metrics)) or "none"
    if metrics.get("confidence") is not None:
        lines.append(f"- confidence: {metrics['confidence']:.2f}")
    return (
        "Analyze these posture metrics and provide brief, friendly feedback (max 2-3 sentences).\n\n"
        "Posture metrics:\n" + "\n".join(lines) + f"\n\nOver the limit, worst first: {problems}"
    )


def fallback_feedback(metrics):
    """Rule-based advice for when the AI coach is unavailable."""
    problems = find_problems(metrics)
    if problems:
        return " ".join(ADVICE[name] for name in problems[:2])
    if metrics.get("posture") == 1:
        return "Great posture! Keep it up. Remember to take breaks every 30 minutes."
    return "Please adjust your posture."
