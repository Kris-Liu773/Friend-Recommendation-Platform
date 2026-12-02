import json

def round6(x):
    if isinstance(x,float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: round6(v) for k, v in x.items()}
    if isinstance(x,list):
        return [round6(v) for v in x]
    return x

def success(statusCode, data):
    return{
        "statusCode": statusCode,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": "success", "data": round6(data)})
    }

def error(statusCode, message):
    return{
        "statusCode": statusCode,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": message, "data": []})
    }