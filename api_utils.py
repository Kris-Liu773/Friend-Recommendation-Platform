import json

def success(statusCode, data):
    return{
        "statusCode": statusCode,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": "success", "data": data})
    }

def error(statusCode, data):
    return{
        "statusCode": statusCode,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": "success", "data": []})
    }