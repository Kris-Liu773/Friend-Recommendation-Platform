"""Generate the team's small/demo datasets and independent expected results.

Run from the project root:
    python tools/generate_demo_data.py
    python tools/generate_demo_data.py --dataset small
    python tools/generate_demo_data.py --dataset demo --seed 42
    python tools/generate_demo_data.py --seed 42 --output data/demo_seed.json

The default writes four JSON files to the project's data/ directory:
    seed.json, expected_results.json,
    demo_seed.json, demo_expected_results.json.

The small dataset is the fixed nine-user fixture (train on users 1-8,
then classify user 9). The demo contains 60 users, with a new user 61
provided in its expected-results file for classification after training.
--seed controls demo data generation; both training fixtures use seed=42.

Expected results use the reference calculations below, not imports from
server/algorithms. Recommendation preferences are bidirectional. Equal
recommendation scores choose the smaller ID; equal group scores choose
the larger ID, matching the team's current implementation.
"""

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import random


FEATURE_NAMES = (
    "music", "sports", "gaming", "reading",
    "hiking", "movies", "cooking", "photography",
)


def make_user(user_id, username, location, interests):
    return {
        "user_id": user_id,
        "username": username,
        "location": location,
        "interests": [name for name in FEATURE_NAMES if name in interests],
        "gender": None,
        "preferences": {"same_location_only": False},
    }


def make_membership(activity_id, user_id, status, pick_step, score=None):
    return {
        "activity_id": activity_id, "user_id": user_id,
        "status": status, "pick_step": pick_step, "score": score,
    }


def make_fixture(users, edges, training_ids, *, version,
                 holdout_ids=None, activities=None, memberships=None):
    return {
        "fixture_version": version,
        "feature_schema_version": 1,
        "feature_names": list(FEATURE_NAMES),
        "users": users,
        "friend_edges": [list(edge) for edge in sorted(edges)],
        "training": {
            "user_ids": training_ids, "k": 3, "seed": 42,
            "max_iter": 100, "tolerance": 1e-6,
        },
        "holdout_user_ids": [] if holdout_ids is None else holdout_ids,
        "activities": [] if activities is None else activities,
        "memberships": [] if memberships is None else memberships,
    }


def generate_small_data():
    rows = [
        (1, "alex", "evanston", ["music", "sports"]),
        (2, "blair", "evanston", ["music", "sports", "hiking"]),
        (3, "casey", "evanston", ["music", "sports", "reading", "movies"]),
        (4, "drew", "evanston", ["music", "hiking"]),
        (5, "ellis", "evanston", ["sports", "gaming", "reading"]),
        (6, "frankie", "evanston", ["music", "reading"]),
        (7, "gray", "chicago", ["gaming", "movies"]),
        (8, "harper", "chicago", ["reading", "cooking", "photography"]),
        (9, "indigo", "chicago", ["music", "sports", "hiking"]),
    ]
    activity = {
        "activity_id": 101, "organizer_id": 1, "title": "Music meetup",
        "interest_code": "music", "location": "evanston", "capacity": 4,
    }
    return make_fixture(
        [make_user(*row) for row in rows],
        [(1, 6), (2, 7), (3, 8), (4, 7), (5, 6)],
        list(range(1, 9)), version="team-plan-v1", holdout_ids=[9],
        activities=[activity],
        memberships=[make_membership(101, 1, "accepted", 0)],
    )


def generate_demo_data(seed=42):
    rng = random.Random(seed)
    core_interests = [("music", "movies"), ("sports", "hiking"), ("reading", "cooking")]
    users = []
    for user_id in range(1, 61):
        core = core_interests[(user_id - 1) // 20]
        interests = []
        for name in FEATURE_NAMES:
            if name in core or rng.random() < 0.15:
                interests.append(name)
        location = "evanston" if user_id % 2 else "chicago"
        users.append(make_user(user_id, f"demo{user_id:03d}", location, interests))

    # A ring in each group guarantees at least two friends per user.
    edges = set()
    for start in (1, 21, 41):
        for user_id in range(start, start + 20):
            friend_id = start if user_id == start + 19 else user_id + 1
            edges.add(tuple(sorted((user_id, friend_id))))

    # Continue the same RNG, visiting absent unordered pairs in ID order.
    for low in range(1, 61):
        for high in range(low + 1, 61):
            if (low, high) in edges:
                continue
            same_group = (low - 1) // 20 == (high - 1) // 20
            if rng.random() < (0.20 if same_group else 0.03):
                edges.add((low, high))

    return make_fixture(users, edges, list(range(1, 61)), version="team-plan-demo-v1")


# Independent reference calculations for the expected-results JSON files.
def _friend_sets(data):
    friends = {u["user_id"]: set() for u in data["users"]}
    for a, b in data["friend_edges"]:
        friends[a].add(b)
        friends[b].add(a)
    return friends


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def _pair(a, b, friends):
    interests = _jaccard(set(a["interests"]), set(b["interests"]))
    a_friends, b_friends = friends[a["user_id"]], friends[b["user_id"]]
    friend_similarity = _jaccard(a_friends, b_friends)
    same_location = a["location"] == b["location"]
    return 0.6 * interests + 0.3 * friend_similarity + 0.1 * same_location, {
        "interest_similarity": interests, "friend_similarity": friend_similarity,
        "mutual_friend_count": len(a_friends & b_friends), "same_location": same_location,
    }


def _recommend(data, user_id, limit, overrides):
    users = deepcopy(data["users"])
    by_id = {u["user_id"]: u for u in users}
    for override in overrides:
        by_id[override["user_id"]]["preferences"]["same_location_only"] = override["same_location_only"]
    target = by_id[user_id]
    friends = _friend_sets(data)
    ranked = []
    for other in users:
        other_id = other["user_id"]
        if other_id == user_id or other_id in friends[user_id]:
            continue
        restricted = target["preferences"]["same_location_only"] or other["preferences"]["same_location_only"]
        if restricted and target["location"] != other["location"]:
            continue
        score, reasons = _pair(target, other, friends)
        ranked.append({"user_id": other_id, "score": score, "reasons": reasons})
    return sorted(ranked, key=lambda row: (-row["score"], row["user_id"]))[:limit]


def _vector(user):
    return [float(name in user["interests"]) for name in FEATURE_NAMES]


def _distance_squared(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def _nearest(vector, centers):
    return min((_distance_squared(vector, center), index) for index, center in enumerate(centers))


def _classify(user, model):
    squared, group = _nearest(_vector(user), model["centroids"])
    return {"user_id": user["user_id"], "cluster_id": group, "distance": math.sqrt(squared)}


def _train(data):
    settings = data["training"]
    users = sorted((u for u in data["users"] if u["user_id"] in settings["user_ids"]), key=lambda u: u["user_id"])
    vectors = [_vector(u) for u in users]
    initial = random.Random(settings["seed"]).sample(range(len(users)), settings["k"])
    centers = [vectors[index][:] for index in initial]
    for iteration in range(1, settings["max_iter"] + 1):
        labels = [_nearest(vector, centers)[1] for vector in vectors]
        updated = []
        for group, old in enumerate(centers):
            members = [vector for vector, label in zip(vectors, labels) if label == group]
            updated.append([sum(column) / len(members) for column in zip(*members)] if members else old[:])
        movement = max(math.sqrt(_distance_squared(old, new)) for old, new in zip(centers, updated))
        centers = updated
        if movement <= settings["tolerance"]:
            break
    model = {
        "feature_schema_version": 1, "feature_names": list(FEATURE_NAMES),
        "k": settings["k"], "centroids": centers, "seed": settings["seed"],
        "max_iter": settings["max_iter"], "tolerance": settings["tolerance"], "iterations": iteration,
    }
    return model, [_classify(u, model) for u in users], [users[i]["user_id"] for i in initial]


def _group_rank(data, activity, memberships):
    accepted_ids = [m["user_id"] for m in memberships if m["status"] == "accepted"]
    if len(accepted_ids) >= activity["capacity"] or any(m["status"] == "pending" for m in memberships):
        return []
    if not accepted_ids:
        raise ValueError("An activity must have an accepted organizer.")
    by_id = {u["user_id"]: u for u in data["users"]}
    excluded = {m["user_id"] for m in memberships}
    friends = _friend_sets(data)
    ranked = []
    for user in data["users"]:
        if (user["user_id"] in excluded or user["location"] != activity["location"]
                or activity["interest_code"] not in user["interests"]):
            continue
        total = sum(_pair(user, by_id[member_id], friends)[0] for member_id in accepted_ids)
        compatibility = total / len(accepted_ids)
        ranked.append({
            "user_id": user["user_id"], "score": 0.7 * total / len(accepted_ids) + 0.3,
            "reasons": {"group_compatibility": compatibility, "activity_interest_match": True},
        })
    return sorted(ranked, key=lambda row: (-row["score"], -row["user_id"]))


def _group_cases(data):
    activity = deepcopy(data["activities"][0]) if data["activities"] else {
        "activity_id": 101, "organizer_id": 1, "title": "Music meetup",
        "interest_code": "music", "location": "evanston", "capacity": 4,
    }
    initial = [make_membership(activity["activity_id"], activity["organizer_id"], "accepted", 0)]
    cases = []

    def add_case(name, records):
        ranking = _group_rank(data, activity, records)
        cases.append({"name": name, "activity": deepcopy(activity), "memberships": deepcopy(records),
                      "expected": ranking[0] if ranking else None, "ranked_candidates": ranking})
        return ranking[0] if ranking else None

    def invitation(candidate, status, step):
        return make_membership(activity["activity_id"], candidate["user_id"], status, step, candidate["score"])

    first = add_case("initial", initial)
    if first is not None:
        accepted = initial + [invitation(first, "accepted", 1)]
        second = add_case("after_first_accepts", accepted)
        if second is not None:
            add_case("after_next_candidate_rejects", accepted + [invitation(second, "rejected", 2)])
        add_case("pending_invitation", initial + [invitation(first, "pending", 1)])

    full = deepcopy(initial)
    while len(full) < activity["capacity"]:
        candidates = _group_rank(data, activity, full)
        if not candidates:
            raise ValueError("Generated activity does not have enough eligible users.")
        full.append(invitation(candidates[0], "accepted", len(full)))
    add_case("full", full)
    excluded = deepcopy(initial)
    for user in data["users"]:
        if user["user_id"] != activity["organizer_id"]:
            excluded.append(make_membership(activity["activity_id"], user["user_id"], "rejected", len(excluded)))
    add_case("no_candidates", excluded)
    return cases


def generate_expected_results(data, dataset, generation_seed=42):
    model, assignments, initial_ids = _train(data)
    recommendation_cases = []

    def add_recommendation(name, user_id, limit=5, overrides=None):
        overrides = [] if overrides is None else overrides
        rows = _recommend(data, user_id, limit, overrides)
        recommendation_cases.append({"name": name, "user_id": user_id, "limit": limit,
                                     "preference_overrides": overrides, "expected": rows})

    for user_id in ([1] if dataset == "small" else [1, 21, 41]):
        add_recommendation(f"user_{user_id}", user_id)
    add_recommendation("user_1_same_location_only", 1,
                       overrides=[{"user_id": 1, "same_location_only": True}])
    by_id = {u["user_id"]: u for u in data["users"]}
    all_candidates = _recommend(data, 1, len(by_id), [])
    cross_city = next(row["user_id"] for row in all_candidates if by_id[row["user_id"]]["location"] != by_id[1]["location"])
    add_recommendation("candidate_requires_same_location", 1, limit=len(by_id),
                       overrides=[{"user_id": cross_city, "same_location_only": True}])

    holdout_users = [by_id[uid] for uid in data["holdout_user_ids"]]
    if dataset == "demo":
        holdout_users = [make_user(61, "demo061", "evanston", ["music", "movies", "photography"])]
    return {
        "expected_results_version": 1,
        "dataset": dataset,
        "seed_file": "seed.json" if dataset == "small" else "demo_seed.json",
        "generation_seed": None if dataset == "small" else generation_seed,
        "numeric_tolerance": 1e-6,
        "rules": {
            "recommendation_preferences": "bidirectional_same_location_only",
            "recommendation_tie_break": "lower_user_id",
            "group_tie_break": "higher_user_id",
            "clustering_tie_break": "lower_cluster_id",
        },
        "training": deepcopy(data["training"]),
        "recommendation_cases": recommendation_cases,
        "initial_centroid_user_ids": initial_ids,
        "model_payload": model,
        "training_assignments": assignments,
        "holdout_cases": [{"user": deepcopy(u), "expected": _classify(u, model)} for u in holdout_users],
        "group_matching_cases": _group_cases(data),
    }


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(path.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", choices=("small", "demo", "both"), default=None)
    parser.add_argument("--seed", type=int, default=42, help="Demo data RNG seed; K-means training uses 42.")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    parser.add_argument("--output", type=Path, help="Single seed-file path; without --dataset this selects demo mode.")
    args = parser.parse_args()
    mode = args.dataset or ("demo" if args.output is not None else "both")
    if mode == "both" and args.output is not None:
        parser.error("Use --output-dir with --dataset both, or select one dataset with --output.")

    for dataset in (("small", "demo") if mode == "both" else (mode,)):
        data = generate_small_data() if dataset == "small" else generate_demo_data(args.seed)
        expected = generate_expected_results(data, dataset, args.seed)
        seed_name = "seed.json" if dataset == "small" else "demo_seed.json"
        expected_name = "expected_results.json" if dataset == "small" else "demo_expected_results.json"
        seed_path = args.output if args.output is not None else args.output_dir / seed_name
        expected_path = seed_path.parent / expected_name
        if seed_path.resolve() == expected_path.resolve():
            parser.error("The seed-file path must differ from its expected-results file.")
        expected["seed_file"] = seed_path.name
        write_json(seed_path, data)
        write_json(expected_path, expected)


if __name__ == "__main__":
    main()
