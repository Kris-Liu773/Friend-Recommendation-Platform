import json
import os
import sys
from configparser import ConfigParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import datatier

args = sys.argv[1:]
data = json.loads(Path(args[0]).read_text())
skip = [] if "--all-users" in args else data.get("holdout_user_ids", [])
users = [u for u in data["users"] if u["user_id"] not in skip]

configur = ConfigParser()
configur.read(os.environ.get("FRIENDAPP_SERVER_CONFIG", ROOT / "friendapp-server-config.ini"))
dbConn = datatier.get_dbConn(configur.get('rds', 'endpoint'), int(configur.get('rds', 'port_number')),
                             configur.get('rds', 'user_name'), configur.get('rds', 'user_pwd'),
                             configur.get('rds', 'db_name'))

with dbConn.cursor() as cur:
  if "--schema" in args:
    sql = (ROOT / "database" / "schema.sql").read_text()
    sql = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))
    for stmt in sql.split(";"):
      if stmt.strip():
        cur.execute(stmt)

  for u in users:
    cur.execute("INSERT INTO users (user_id, username, location, gender, same_location_only) VALUES (%s, %s, %s, %s, %s);",
                [u["user_id"], u["username"], u["location"], u["gender"], u["preferences"]["same_location_only"]])
    for code in set(u["interests"]):
      cur.execute("INSERT INTO user_interests (user_id, interest_code) VALUES (%s, %s);", [u["user_id"], code])

  for a, b in data["friend_edges"]:
    if a not in skip and b not in skip:
      cur.execute("INSERT INTO friendships (user_low, user_high) VALUES (%s, %s);", [min(a, b), max(a, b)])

  if "--activities" in args:
    for a in data["activities"]:
      cur.execute("INSERT INTO activities (activity_id, organizer_id, title, interest_code, location, capacity) VALUES (%s, %s, %s, %s, %s, %s);",
                  [a["activity_id"], a["organizer_id"], a["title"], a["interest_code"], a["location"], a["capacity"]])
    for m in data["memberships"]:
      cur.execute("INSERT INTO activity_members (activity_id, user_id, status, pick_step, score) VALUES (%s, %s, %s, %s, %s);",
                  [m["activity_id"], m["user_id"], m["status"], m["pick_step"], m["score"]])

dbConn.commit()
dbConn.close()
print("loaded", len(users), "users")