from apps.core.models import SystemConfig

DEFAULT_SYSTEM_CONFIG = {
    "readiness_weights": {
        "value": {"technical": 0.30, "aptitude": 0.20, "projects": 0.25, "interview": 0.25},
        "description": "Weights for Placement Readiness Score (must sum to 1.0).",
    },
    "readiness_bands": {
        "value": [
            {"max": 39, "label": "Needs significant improvement"},
            {"max": 59, "label": "Developing"},
            {"max": 74, "label": "Progressing"},
            {"max": 89, "label": "Preparation strong"},
            {"max": 100, "label": "Highly prepared"},
        ],
        "description": "Upper bounds and labels for readiness display score bands.",
    },
    "gap_thresholds": {
        "value": {"high": 6.0, "medium": 3.0},
        "description": "Priority score thresholds for High and Medium skill gaps.",
    },
    "profile_completion_weights": {
        "value": {"personal": 15, "academic": 20, "technical": 25, "career": 15, "professional": 25},
        "description": "Section weights for Profile Completion % (sum to 100).",
    },
    "adaptive_thresholds": {
        "value": {"harder": 80, "same": 50},
        "description": "Accuracy % thresholds for adaptive practice difficulty recommendations.",
    },
    "min_questions_for_level": {
        "value": 5,
        "description": "Minimum number of linked questions required to assign an assessed skill level.",
    },
    "training_thresholds": {
        "value": {"medium_pct": 40.0, "high_pct": 60.0},
        "description": "Batch gap % thresholds for automatic training recommendations.",
    },
}


def init_default_config():
    for key, cfg in DEFAULT_SYSTEM_CONFIG.items():
        SystemConfig.objects.get_or_create(
            key=key,
            defaults={"value": cfg["value"], "description": cfg["description"]},
        )


def get_config(key: str, default=None):
    obj = SystemConfig.objects.filter(key=key).first()
    if obj is None:
        return default if default is not None else DEFAULT_SYSTEM_CONFIG.get(key, {}).get("value")
    return obj.value


def get_readiness_weights():
    return get_config("readiness_weights", DEFAULT_SYSTEM_CONFIG["readiness_weights"]["value"])


def get_readiness_bands():
    return get_config("readiness_bands", DEFAULT_SYSTEM_CONFIG["readiness_bands"]["value"])


def get_gap_thresholds():
    return get_config("gap_thresholds", DEFAULT_SYSTEM_CONFIG["gap_thresholds"]["value"])


def get_profile_weights():
    return get_config("profile_completion_weights", DEFAULT_SYSTEM_CONFIG["profile_completion_weights"]["value"])


def get_adaptive_thresholds():
    return get_config("adaptive_thresholds", DEFAULT_SYSTEM_CONFIG["adaptive_thresholds"]["value"])


def get_min_questions_for_level():
    return int(get_config("min_questions_for_level", 5))


DEFAULT_CONFIG = {key: cfg["value"] for key, cfg in DEFAULT_SYSTEM_CONFIG.items()}


def get_all_config() -> dict:
    init_default_config()
    return {
        obj.key: {
            "key": obj.key,
            "value": obj.value,
            "description": obj.description,
            "updated_by": obj.updated_by,
            "updated_at": obj.updated_at.isoformat() if obj.updated_at else None,
        }
        for obj in SystemConfig.objects.all().order_by("key")
    }


def set_config(key: str, value, user=None) -> SystemConfig:
    default_desc = DEFAULT_SYSTEM_CONFIG.get(key, {}).get("description", "")
    updated_by = str(user.email) if user and getattr(user, "email", None) else (str(user.id) if user and getattr(user, "id", None) else None)
    obj, _ = SystemConfig.objects.update_or_create(
        key=key,
        defaults={
            "value": value,
            "description": default_desc,
            "updated_by": updated_by,
        },
    )
    return obj


def get_training_thresholds():
    return get_config("training_thresholds", DEFAULT_SYSTEM_CONFIG["training_thresholds"]["value"])
