import json
import datatier
import api_utils

from configparser import ConfigParser

LOCATIONS = ["evanston", "chicago"]
INTERESTS = ["music", "sports", "gaming", "reading", "hiking", "movies", "cooking", "photography"]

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

        if (method, resource) not in [("GET", "/users"),
                                      ("POST", "/users"),
                                      ("POST", "/friendships")]:
            return api_utils.error(404, "route not found")
    except Exception as err:
        print(str(err))
        return api_utils.error(500, str(err))

    finally:
        try:
            dbConn.close()
        except:
            pass


def get_users(dbConn):
    print("Retrieving users...")

    sql = "SELECT user_id, username, location, gender, same_location_only FROM users ORDER BY user_id;"
    rows = datatier.retrieve_all_rows(dbConn, sql)

    sql = "SELECT user_id, interest_code FROM user_interests;"
    interest_rows = datatier.retrieve_all_rows(dbConn, sql)

    interests = {}
    for row in interest_rows:
        interests.setdefault(row[0], []).append(row[1])

        users = []
        for row in rows:
            users.append({
                "user_id": row[0],
                "username": row[1],
                "location": row[2],
                "interests": interests.get(row[0], []),
                "gender": row[3],
                "preferences": {"same_location_only": bool(row[4])}
            })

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

    sql = "INSERT INTO users (username, location, gender, same_location_only) VALUES (%s, %s, %s, %s);"
    modified = datatier.perform_acion(dbConn, sql, [username, location, gender, same_location_only])

    if modified != 1:
        return api_utils.error(500, "INTERNAL ERROR: Insert Failed")

    sql = "SELECT user_id FROM users WHERE username = %s;"
    row = datatier.retrieve_one_row(dbConn,sql, [username])
    user_id = row[0]

    print(user_id)

    print("Inserting interests into database")

    sql = "INSERT INTO user_interests (user_id, interest_code) VALUES(%s, %s);"
    for code in set(interests):
        datatier.perform_action(dbConn,sql, [user_id, code])

    print("Returning user_id")
    return api_utils.success(201, {"user_id": user_id})

def create_friendship(dbConn, body):
    print("Creating Friendship...")

    if "user_id" not in body or "friend_id" not in body:
        return api_utils.error(400, "missing user_id or friend_id in body")

    user_id = body["user_id"]
    friend_id = body[:"friend_id"]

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

    sql = "INSERT IGNORE INTO friendships (user_low, user_high) VALUES (%s. %s);"
    modified = datatier.perform_action(dbConn, sql, [user_low, user_high])

    created = (modified == 1)

    print("Created: ", created)

    return api_utils.success(201 if created else 200, {"user_low": user_low, "user_high": user_high, "created": created})
