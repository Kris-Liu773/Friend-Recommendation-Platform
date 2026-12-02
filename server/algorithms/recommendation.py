from common.contracts import User, Recommendation, FriendEdge
from algorithms.features import build_friend_map, pair_score
def recommend_users(user_id: int, users: list[User],
                    friend_edges:list[FriendEdge], limit: int = 5) -> list[Recommendation]:
    user = None
    for i in range(len(users)):
        if users[i]["user_id"] == user_id:
            user = users[i]
    if user is None:
        raise ValueError
    friend_map = build_friend_map(users, friend_edges)
    friend_set = friend_map[user["user_id"]]
    candidate = []
    for k in range(len(users)):
        if users[k]["user_id"] in friend_set:
            continue
        if users[k]["user_id"] == user_id:
            continue
        if user["preferences"]["same_location_only"] \
            or users[k]["preferences"]["same_location_only"]: # small change: bidirectional preferences
            if user["location"] != users[k]["location"]:
                continue
        candidate.append(users[k])
    candidate_rank = []
    for j in range(len(candidate)):
        score, reason = pair_score(user, candidate[j], friend_map)
        candidate_rank.append((score, candidate[j]["user_id"], reason))
    candidate_rank.sort(key= lambda item:(-item[0], item[1]))# descending score, same score, ascending on user id
    candidate_reco = []
    for t in range(min(limit, len(candidate_rank))):
        candidate_reco.append(Recommendation(user_id= candidate_rank[t][1], 
                                             score= candidate_rank[t][0],
                                             reasons= candidate_rank[t][2]))
    return candidate_reco
