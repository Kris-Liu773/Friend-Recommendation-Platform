from common.contracts import User, Activity, Membership, FriendEdge, Candidate, GroupReasons
from algorithms.features import build_friend_map, pair_score
def select_next_member(activity: Activity, memberships: list[Membership], 
                       users: list[User], friend_edges: list[FriendEdge]) \
                        -> Candidate|None:
    accepted = []
    existed = []
    acc_sum = 0
    for x in memberships:
        exist_user = None
        for user in users:
            if user["user_id"] == x["user_id"]:
                exist_user = user
                existed.append(user["user_id"])
                break
        if exist_user == None:
            raise ValueError()
        if x["status"] == "accepted":
            accepted.append(exist_user)
            acc_sum += 1
        elif x['status'] == 'pending':
            return None
    if acc_sum >= activity["capacity"]:
        return None
    relation = build_friend_map(users, friend_edges)
    cand = []
    for i in users:
        if i["location"] == activity["location"] \
        and activity['interest_code'] in i["interests"] \
        and i["user_id"] not in existed:
            cand.append(i)
    if len(cand) == 0:
        return None

    score = []
    for j in cand:
        compat = 0.0
        num_acc = 0
        for k in accepted:
            compat += pair_score(j, k, relation)[0]
            num_acc += 1
        if num_acc == 0:
            raise ValueError("No one accepted")
        result = 0.7 * compat/num_acc + 0.3 * 1
        score.append((result, j["user_id"], compat/num_acc))

    
    return Candidate(user_id= max(score)[1], score= max(score)[0], reasons= \
                     GroupReasons(
                         group_compatibility= max(score)[2],\
                         activity_interest_match= True
                     ))