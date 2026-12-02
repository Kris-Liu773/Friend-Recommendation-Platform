from typing import Literal, TypedDict

class Preferences(TypedDict):
    same_location_only: bool

class User(TypedDict):
    user_id: int
    username: str
    location: str
    interests: list[str]
    gender: str | None
    preferences: Preferences

FriendEdge = tuple[int, int]

class Activity(TypedDict):
    activity_id: int
    organizer_id: int
    title: str
    interest_code: str
    location: str
    capacity: int

class Membership(TypedDict):
    activity_id: int
    user_id: int
    status: Literal["pending", "accepted", "rejected"]
    pick_step: int
    score: float | None

class RecommendationReasons(TypedDict):
    interest_similarity: float
    friend_similarity: float
    mutual_friend_count: int
    same_location: bool

class Recommendation(TypedDict):
    user_id: int
    score: float
    reasons: RecommendationReasons

class GroupReasons(TypedDict):
    group_compatibility: float
    activity_interest_match: bool

class Candidate(TypedDict):
    user_id: int
    score: float
    reasons: GroupReasons

class ModelPayload(TypedDict):
    feature_schema_version: int
    feature_names: list[str]
    k: int
    centroids: list[list[float]]
    seed: int
    max_iter: int
    tolerance: float
    iterations: int

class StoredModel(ModelPayload):
    model_version: str

class ClusterAssignment(TypedDict):
    user_id: int
    cluster_id: int
    distance: float


