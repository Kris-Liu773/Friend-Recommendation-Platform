from common.contracts import FriendEdge, User, RecommendationReasons

feat_name = ("music", "sports", "gaming", "reading", "hiking", "movies", "cooking", "photography")

def interests_to_vec(interests: list[str]) -> list[float]:
    int_vec = [0.0, 0.0,0.0, 0.0, 0.0, 0.0,0.0, 0.0]
    for i in range(len(interests)):
        if  interests[i] in feat_name:
            int_vec[feat_name.index(interests[i])] = 1.0
        else:
            raise ValueError
    return int_vec

def jaccard_interest(set_a : list[str] , set_b: list[str] ) -> float:
    avec = interests_to_vec(set_a)
    bvec = interests_to_vec(set_b)
    sum = 0
    com = 0
    for i in range(8):
        if avec[i] == 1.0 and bvec[i] ==1.0:
            sum += 1
            com += 1
        elif avec[i] != bvec[i]:
            sum += 1
    if sum == 0:
        return 0.0 
    return com / sum            

def build_friend_map(users: list[User], friend_edges: list[FriendEdge]) -> dict[int, set[int]]:
    relationship = {}
    for u in users:
        relationship[u["user_id"]] = set()
    for i in friend_edges:
        if i[0] not in relationship or i[1] not in relationship:
            raise ValueError("Users not found ")
        else:
                relationship[i[0]].add(i[1])
                relationship[i[1]].add(i[0])

    return relationship

def jaccard_friend(set_a : set[int] , set_b: set[int] ) -> float:
    if len(set_a) == 0 or len(set_b) == 0:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)
def pair_score(user_a: User, user_b : User, friendmap:dict[int, set[int]]) -> tuple[float, RecommendationReasons]: 
    #The weight ratio of interesent simiarlity, frend overlapping/similarity, location is 6: 3: 1
    int_sim = jaccard_interest(user_a["interests"], user_b["interests"])
    fri_sim = jaccard_friend(friendmap[user_a["user_id"]], friendmap[user_b["user_id"]])
    loc_sim = (user_a["location"] == user_b["location"])
    result = 0.6 * int_sim +  0.3 * fri_sim + 0.1 *  loc_sim
    return  (result, {"interest_similarity": int_sim, "friend_similarity": fri_sim, 
                      "mutual_friend_count": len(friendmap[user_a["user_id"]] & friendmap[user_b["user_id"]]),
        "same_location": (user_a["location"] == user_b["location"])})