import json
import re
import uuid
import datatier
import api_utils

from configparser import ConfigParser
from algorithms.recommendation import recommend_users
from algorithms.group_match import select_next_member
from algorithms.clustering import train_kmeans, assign_cluster

LOCATIONS = ["evanston", "chicago"]
INTERESTS = ["music", "sports", "gaming", "reading", "hiking", "movies", "cooking", "photography"]

ROUTES = [("GET", "/users"),
          ("POST", "/users"),
          ("POST", "/friendships"),
          ("GET", "/users/{user_id}/recommendations"),
          ("POST", "/activities"),
          ("GET", "/activities/{activity_id}"),
          ("POST", "/activities/{activity_id}/invitations/next"),
          ("PUT", "/activities/{activity_id}/invitations/{user_id}"),
          ("POST", "/clusters/train"),
          ("POST", "/users/{user_id}/cluster-assignment"),
          ("GET", "/models"),
          ("GET", "/models/{model_version}")]

def lambda_handler(event, context):
    dbConn = None

    try:
        print("Starting..")

        method = event.get("httpMethod")
        resource = event.get("resource")

        print(method)
        print(resource)

        if method == "GET" and resource == "/ping":
            return api_utils.success(200, {"status": "ok"})

        if (method, resource) not in ROUTES:
            return api_utils.error(404, "route not found")

        params = {**(event.get("pathParameters") or {}), **(event.get("queryStringParameters") or {})}

        for name,value in params.items():
            if name == "model_version":
                continue
            if not value.isascii() or not value.isdigit() or int(value) < 1:
                return api_utils.error(400, name + " must be a positive integer")
            params[name] = int(value)

        body = {}
        if event.get("body"):
            try:
                body = json.loads(event["body"])
            except json.JSONDecodeError:
                return api_utils.error(400, "body is not valid JSON")

            if not isinstance(body, dict):
                return api_utils.error(400, "body must be a JSON object")

        config_file = 'friendapp-server-config.ini'
        configur = ConfigParser()
        configur.read(config_file)

        rds_endpoint = configur.get('rds', 'endpoint')
        rds_portnum = int(configur.get('rds', 'port_number'))
        rds_username = configur.get('rds', 'user_name')
        rds_pwd = configur.get('rds', 'user_pwd')
        rds_dbname = configur.get('rds', 'db_name')

        dbConn = datatier.get_dbConn(rds_endpoint, rds_portnum, rds_username, rds_pwd, rds_dbname)

        if resource == "/users" and method == "GET":
            return get_users(dbConn)
        if resource  == "/users":
            return create_user(dbConn, body)
        if resource == "/friendships":
            return create_friendship(dbConn, body)
        if resource == "/users/{user_id}/recommendations":
            return get_recommendations(dbConn, params)
        if resource == "/activities":
            return create_activity(dbConn, body)
        if resource == "/activities/{activity_id}":
            return get_activity(dbConn,params)
        if resource == "/activities/{activity_id}/invitations/next":
            return next_invitation(dbConn,params)
        if resource == "/activities/{activity_id}/invitations/{user_id}":
            return decide_invitation(dbConn,params,body)
        if resource == "/clusters/train":
            return train_model(dbConn,body,configur)
        if resource == "/users/{user_id}/cluster-assignment":
            return assign_user(dbConn, params, body, configur)
        if resource == "/models":
            return list_models(dbConn)
        return get_model(dbConn, params, configur)

    except ValueError as err:
        return api_utils.error(400, str(err) or "invald input")
        
    except Exception as err:
        print(str(err))
        return api_utils.error(500, str(err))

    finally:
        try:
            dbConn.close()
        except:
            pass

def read_users(dbConn):
    sql = "SELECT user_id, username, location, gender, same_location_only FROM users ORDER BY user_id;"
    rows = datatier.retrieve_all_rows(dbConn,sql)

    sql = "SELECT user_id, interest_code FROM user_interests;"
    interest_rows = datatier.retrieve_all_rows(dbConn,sql)

    interests = {}
    for row in interest_rows:
        interests.setdefault(row[0], []).append(row[1])

    users = []
    for row in rows:
        users.append({
                "user_id": row[0],
                "username": row[1],
                "location": row[2],
                "interests": sorted(interests.get(row[0], []),key=INTERESTS.index),
                "gender": row[3],
                "preferences": {"same_location_only": bool(row[4])}
            })

    return users

def read_friend_edges(dbConn):
    sql = "SELECT user_low, user_high FROM friendships;"
    return [tuple(row) for row in datatier.retrieve_all_rows(dbConn,sql)]


ACTIVITY_FIELDS = ["activity_id", "organizer_id", "title", "interest_code","location","capacity"]
MEMBER_FIELDS = ["activity_id", "user_id", "status", "pick_step", "score"]


def read_activity(dbCursor, activity_id, lock=False):
    sql = "SELECT " + ", ".join(ACTIVITY_FIELDS) + " FROM activities WHERE activity_id = %s"
    if lock:
        sql += " FOR UPDATE"

    dbCursor.execute(sql, [activity_id])
    row = dbCursor.fetchone()

    if row is None:
        return None, None
    sql = "SELECT " + ", ".join(MEMBER_FIELDS) + " FROM activity_members WHERE activity_id = %s ORDER BY pick_step;"
    dbCursor.execute(sql, [activity_id])
    members = [dict(zip(MEMBER_FIELDS,r)) for r in dbCursor.fetchall()]

    return dict(zip(ACTIVITY_FIELDS, row)), members

def read_models(dbConn, model_version=None):
    sql = """SELECT m.model_version, m.trained_at, m.k, m.training_user_count, COUNT(uc.user_id), m.s3_key
    FROM cluster_models m
    LEFT JOIN user_clusters uc ON uc.model_version = m.model_version """
    if model_version:
        sql += "WHERE m.model_version = %s "
    sql += "GROUP BY m.model_version ORDER BY m.trained_at DESC, m.model_version;"

    rows = datatier.retrieve_all_rows(dbConn, sql, [model_version] if model_version else [])

    models = []
    for row in rows:
        models.append(({"model_version": row[0],
                        "trained_at": row[1].strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "k": row[2],
                        "training_user_count": row[3],
                        "assigned_user_count": row[4]}, row[5]))
    return models

def get_bucket(configur):
    import boto3

    s3 = boto3.resource('s3', region_name = configur.get('bucket', 'region_name'))
    return s3.Bucket(configur.get('bucket', 'bucket_name'))

def is_uuid(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", value)

def get_users(dbConn):
    print("Retrieving users...")

    users = read_users(dbConn)

    return api_utils.success(200, users)


def create_user(dbConn, body):
    print("Creating users...")

    if "username" not in body or "location" not in body or "interests" not in body:
        return api_utils.error(400, "missing username, location or interests in body")

    username = body["username"]
    location = body["location"]
    interests = body["interests"]
    gender = body.get("gender")
    preferences = body.get("preferences") or {}

    print(username)
    print(location)
    print(interests)

    if not isinstance(username, str) or not (3 <= len(username) <= 32):
        return api_utils.error(400, "username must be 3-32 characters")

    if location not in LOCATIONS:
        return api_utils.error(400, "location must be evanston or chicago")

    if not isinstance(interests, list) or any(i not in INTERESTS for i in interests):
        return api_utils.error(400, "interests must be a list of: " + ", ".join(INTERESTS))

    if gender is not None and (not isinstance(gender, str) or len(gender) > 32):
        return api_utils.error(400, "gender must be a string of at most 32 characters")

    if not isinstance(preferences, dict):
        return api_utils.error(400, "preferences must be an object")

    same_location_only = preferences.get("same_location_only", False)

    if not isinstance(same_location_only, bool):
        return api_utils.error(400, "same_location_only must be true or false")


    print("Checking username..")

    sql = "SELECT user_id FROM users WHERE username = %s;"
    row = datatier.retrieve_one_row(dbConn, sql, [username])

    if row is not None:
        return api_utils.error(409, "username already exists")

    with datatier.transaction(dbConn) as dbCursor:

        sql = "INSERT INTO users (username, location, gender, same_location_only) VALUES (%s, %s, %s, %s);"
        dbCursor.execute(sql, [username, location, gender, same_location_only])

        user_id = dbCursor.lastrowid

        sql = "INSERT INTO user_interests (user_id, interest_code) VALUES(%s, %s);"
        for code in set(interests):
            dbCursor.execute(sql, [user_id, code])

    print("Returning user_id")
    return api_utils.success(201, {"user_id": user_id})

def create_friendship(dbConn, body):
    print("Creating Friendship...")

    if "user_id" not in body or "friend_id" not in body:
        return api_utils.error(400, "missing user_id or friend_id in body")

    user_id = body["user_id"]
    friend_id = body["friend_id"]

    print(user_id)
    print(friend_id)

    if type(user_id) is not int or type(friend_id) is not int:
        return api_utils.error(400, "user_id and friend_id must be integers")

    if user_id == friend_id:
        return api_utils.error(400, "Cannot befriend yourself, mate!")

    user_low = min(user_id, friend_id)
    user_high = max(user_id, friend_id)

    print("Looking up users..")

    sql = "SELECT COUNT(*) FROM users WHERE user_id IN (%s, %s);"
    row = datatier.retrieve_one_row(dbConn, sql, [user_low, user_high])

    if row[0] != 2:
        print("No such user")
        return api_utils.error(404, "User not Found")

    print("Inserting Friendship...")

    sql = "INSERT IGNORE INTO friendships (user_low, user_high) VALUES (%s, %s);"
    modified = datatier.perform_action(dbConn, sql, [user_low, user_high])

    created = (modified == 1)

    print("Created: ", created)

    return api_utils.success(201 if created else 200, {"user_low": user_low, "user_high": user_high, "created": created})

def get_recommendations(dbConn, params):
    print("Recommending users...")
    user_id = params["user_id"]
    limit = params.get("limit", 5)

    if limit > 20:
        return api_utils.error(400, "limit mist be 1-20")

    users = read_users(dbConn)
    edges = read_friend_edges(dbConn)

    if user_id not in [u["user_id"] for u in users]:
        return api_utils.error(404, "user not found")

    recommendations = recommend_users(user_id, users, edges, limit)

    return api_utils.success(200, {"user_id": user_id, "recommendations": recommendations})

def create_activity(dbConn,body):
    print("Creating Activity...")

    for field in ["organizer_id", "title", "interest_code", "location", "capacity"]:
        if field not in body:
            return api_utils.error(400, "missing " + field + " in body")

    organizer_id = body["organizer_id"]
    title = body["title"].strip() if isinstance(body["title"], str) else ""
    interest_code = body["interest_code"]
    location = body["location"]
    capacity = body["capacity"]

    if type(organizer_id) is not int:
        return api_utils.error(400, "organizer_id must be an integer")

    if not (1 <= len(title) <= 100):
        return api_utils.error(400, "title must be 1-100 characters")

    if interest_code not in INTERESTS:
        return api_utils.error(400, "interest_code must be one of: " + ", ".join(INTERESTS))

    if location not in LOCATIONS:
        return api_utils.error(400, "location must be Evanston or Chicago")
    if type(capacity) is not int or not (2<=capacity<=20):
        return api_utils.error(400, "capacity must be an integer from 2 to 20")

    with datatier.transaction(dbConn) as dbCursor:
        dbCursor.execute("SELECT 1 FROM users WHERE user_id = %s;", [organizer_id])
        if dbCursor.fetchone() is None:
            return api_utils.error(404, "organizer not found")

        sql = "INSERT INTO activities (organizer_id, title, interest_code, location, capacity) VALUES (%s, %s, %s, %s, %s);"
        dbCursor.execute(sql, [organizer_id, title, interest_code, location, capacity])

        activity_id = dbCursor.lastrowid

        sql = "INSERT INTO activity_members (activity_id, user_id, status, pick_step, score) VALUES (%s, %s, 'accepted', 0 , NULL);"
        dbCursor.execute(sql, [activity_id, organizer_id])

    return api_utils.success(201, {"activity_id": activity_id})

def get_activity(dbConn, params):
    print("Retrieving Activity....")

    with dbConn.cursor() as dbCursor:
        activity, members = read_activity(dbCursor, params["activity_id"])

    if activity is None:
        return api_utils.error(404, "activity not found")

    accepted = sorted(m["user_id"] for m in members if m["status"] == "accepted")
    pending = [m["user_id"] for m in members if m["status"] == "pending"]

    return api_utils.success(200 , {"activity": activity,
                                    "memberships": members,
                                    "accepted_user_ids": accepted,
                                    "pending_user_id": pending[0] if pending else None,
                                    "remaining_capacity": activity["capacity"] - len(accepted)})


def next_invitation(dbConn,params):
    print("Choosing next invite...")

    activity_id = params["activity_id"]

    with datatier.transaction(dbConn) as dbCursor:
        activity, members = read_activity(dbCursor, activity_id, lock=True)

        if activity is None:
            return api_utils.error(404, "activity not found")

        pending = [m for m in members if m["status"] == "pending"]
        accepted = [m for m in members if m["status"] == "accepted"]
        
        if pending:
            return api_utils.success(200, {"state": "pending", "invitation": pending[0]})

        if len(accepted) >= activity["capacity"]:
            return api_utils.success(200, {"state": "full", "invitation": None})

        pick = select_next_member(activity, members, read_users(dbConn), read_friend_edges(dbConn))

        if pick is None:
            return api_utils.success(200, {"state": "no_candidates", "invitation": None})

        invitation = {"activity_id": activity_id,
                      "user_id": pick["user_id"],
                      "status": "pending",
                      "pick_step": members[-1]["pick_step"] +1,
                      "score": pick["score"]}

        sql = "INSERT INTO activity_members (activity_id, user_id, status, pick_step, score) VALUES (%s, %s, %s, %s, %s);"
        dbCursor.execute(sql, [invitation[f] for f in MEMBER_FIELDS])

    return api_utils.success(201, {"state": "invited", "invitation": invitation, "reasons": pick["reasons"]})

def decide_invitation(dbConn, params, body):
    print("Recording Decision...")

    activity_id = params["activity_id"]
    user_id = params["user_id"]
    status = body.get("status")

    if status not in ["accepted", "rejected"]:
        return api_utils.error(400, "status must be accepted or rejected")

    with datatier.transaction(dbConn) as dbCursor:
        activity, members = read_activity(dbCursor, activity_id, lock=True)

        if activity is None:
            return api_utils.error(404, "activity not found")

        member = next((m for m in members if m["user_id"] == user_id), None)

        if member is None:
            return api_utils.error(404 ,"invitation not found")

        if user_id == activity["organizer_id"]:
            return api_utils.error(409, "organzier membership cannot be changed")

        if member["status"] not in ["pending", status]:
            return api_utils.error(409, "invitation already " + member["status"])

        sql = "UPDATE activity_members SET status = %s WHERE activity_id = %s AND user_id = %s;"
        dbCursor.execute(sql, [status, activity_id, user_id])

    return api_utils.success(200, {"activity_id": activity_id, "user_id": user_id, "status": status})


def train_model(dbConn, body, configur):
    print("Training Model....")

    k = body.get("k")
    seed = body.get("seed", 42)

    if type(k) is not int or not (1 <= k <= 10):
        return api_utils.error(400, "k must be an integer from 1 to 10")

    if type(seed) is not int or seed < 0:
        return api_utils.error(400, "seed must be a non negative integer")

    users = read_users(dbConn)

    if not (k <= len(users) <= 100):
        return api_utils.error(400, "need k <= number of users <= 100 (have " + str(len(users)) + ")")

    model, assignments  = train_kmeans(users, k , seed)

    model_version = str(uuid.uuid4())
    s3_key = "models/" + model_version + ".json"

    model["model_version"] = model_version
    get_bucket(configur).put_object(Key=s3_key, Body=json.dumps(model), ContentType="application/json")

    try:
        with datatier.transaction(dbConn) as dbCursor:
            sql = "INSERT INTO cluster_models (model_version, k, s3_key, trained_at, training_user_count) VALUES (%s, %s, %s, UTC_TIMESTAMP(), %s);"
            dbCursor.execute(sql, [model_version, k, s3_key, len(users)])

            sql = "INSERT INTO user_clusters (user_id, model_version, cluster_id, distance) VALUES (%s, %s, %s, %s);"
            for a in assignments:
                dbCursor.execute(sql, [a["user_id"], model_version, a["cluster_id"], a["distance"]])
    except Exception:
        print("ORPHANED_S3_OBJECT key=" + s3_key)
        raise

    counts = [{"cluster_id": c, "count": sum(1 for a in assignments if a["cluster_id"] == c)} for c in range(k)]

    return api_utils.success(201, {"model_version": model_version, "k":k,
                                   "user_count": len(users), "cluster_counts": counts})

def assign_user(dbConn, params, body, configur):
    print("Assigning user to Cluster....")

    user_id = params["user_id"]
    model_version = body.get("model_version")

    if not is_uuid(model_version):
        return api_utils.error(400, "model_version must be a lowercase UUID")

    user = next((u for u in read_users(dbConn) if u["user_id"] == user_id), None)
    if user is None:
        return api_utils.error(404, "user not found")

    models = read_models(dbConn, model_version)
    if not models:
        return api_utils.error(404, "model not found")

    s3_key = models[0][1]
    model = json.loads(get_bucket(configur).Object(s3_key).get()["Body"].read())
    a = assign_cluster(user, model)

    sql = """INSERT INTO user_clusters (user_id, model_version, cluster_id, distance) VALUES (%s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE cluster_id = VALUES(cluster_id), distance = VALUES(distance);"""

    datatier.perform_action(dbConn, sql, [user_id, model_version, a["cluster_id"], a["distance"]])

    return api_utils.success(200, {"user_id": user_id, "model_version": model_version,
                                   "cluster_id":a["cluster_id"], "distance": a["distance"]})

def list_models(dbConn):
    print("Listing models..")
    return api_utils.success(200, [meta for meta, s3_key in read_models(dbConn)])

def get_model(dbConn, params, configur):
    print("Retrieving model..")
    model_version = params["model_version"]

    if not is_uuid(model_version):
        return api_utils.error(400, "model version must be a lowercase UUID")

    models = read_models(dbConn, model_version)
    if not models:
        return api_utils.error(404,"model not found")

    meta, s3_key = models[0]
    model = json.loads(get_bucket(configur).Object(s3_key).get()["Body"].read())

    sql = """SELECT uc.cluster_id, uc.user_id, u.username, uc.distance
    FROM user_clusters uc JOIN users u ON u.user_id = uc.user_id
    WHERE uc.model_version = %s ORDER BY uc.user_id;"""

    rows = datatier.retrieve_all_rows(dbConn,sql, [model_version])

    meta["feature_names"] = model["feature_names"]
    meta["clusters"] = []

    for c, centroid in enumerate(model["centroids"]):
        members = [{"user_id": r[1], "username": r[2], "distance":r[3]} for r in rows if r[0] == c]
        meta["clusters"].append({"cluster_id":c, "centroid": centroid,
                                 "member_count": len(members), "members": members})

    return api_utils.success(200, meta)