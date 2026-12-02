from common.contracts import User, ModelPayload, ClusterAssignment
from algorithms.features import interests_to_vec
import random
def ist_dist (ist_a: list[float], ist_b: list[float]) -> float:
    if len(ist_a) != len(ist_b):
        raise ValueError(" The two interest vectors should be the same length.")
    else:
        total = 0.0
        for i in range(len(ist_a)):
            total += (ist_a[i] - ist_b[i])**2
        return total
def assign_cluster(user: User, model: ModelPayload) -> ClusterAssignment:
    ist = interests_to_vec(user["interests"])
    centers = model["centroids"]
    best_id = 0
    dist = ist_dist(ist, centers[0])
    for i in range (len(centers)):
        if ist_dist(ist, centers[i]) < dist:
            dist = ist_dist(ist, centers[i])
            best_id = i
    return  ClusterAssignment(user_id = user["user_id"], cluster_id= best_id, distance = dist ** 0.5)
def train_kmeans(users: list[User], k: int, seed: int = 42) -> tuple[ModelPayload, list[ClusterAssignment]]:
    if k < 1 or k > min(10, len(users)) or len(users) > 100:
        raise ValueError()

    users_id_asc = sorted(users, key=lambda u: u["user_id"])
    ists_list = []
    for u in users_id_asc:
        ists_list.append(interests_to_vec(u["interests"]))
    center = random.Random(seed).sample(ists_list, k)


    for step in range(1, 101):
        groups = []
        for y in range(k):
            groups.append([])
        for h in range(len(users)):
            dist = float('inf')
            center_id = -1
            for t in range(k):
                if dist > ist_dist(ists_list[h], center[t]):
                    dist = ist_dist(ists_list[h], center[t])
                    center_id = t
            groups[center_id].append(ists_list[h])
        new_center = []
        for g in range(k):
            if len(groups[g]) > 0 :
                mean_vec = [
                    sum(vec[d] for vec in groups[g])/ len(groups[g])
                    for d in range(8)
                ]
                new_center.append(mean_vec)
            else:
                new_center.append(list(center[g]))
        max_dist = 0.0
                
        for r in range(k):
            cent_dist = ist_dist(center[r], new_center[r]) ** 0.5
            if cent_dist > max_dist:
                max_dist = cent_dist
        center = new_center
        if max_dist <= 1e-6:
            break
    model = ModelPayload( \
        feature_schema_version= 1, feature_names= ["music", "sports", "gaming", "reading", "hiking", "movies", "cooking", "photography"],\
        k = k, centroids = center, seed = seed, max_iter = 100, tolerance = 1e-6, iterations = step \
    )
    cluster = [assign_cluster(u, model) for u in users_id_asc]
    return ( model , cluster)
    